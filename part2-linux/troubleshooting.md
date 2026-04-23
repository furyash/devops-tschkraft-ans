# Part 2A: Linux System Administration (Troubleshooting)

*Mentorship Note: Systematic troubleshooting saves hours of guesswork. We always start from the bottom of the OSI model (Network/Connectivity) and work our way up to the Application layer (SSH daemon, Resources, Logs).*

### Diagnostic Flowchart
```text
SSH Timeout to 10.0.1.50
        │
  aws ec2 describe-instances (confirm instance is running)
        │
   ping / nc -zv :22
        │
   ┌────┴──────────────────────────┐
   │ FAILS                         │ SUCCEEDS
   │                               │
 Check:                        ssh -vvv
 ├─ SG rules                       │
 ├─ NACL                           │
 ├─ Route tables           ┌───────┴───────┐
 └─ Instance status        │ HANGS         │ REFUSED
                           │               │
                     Check via SSM:    Check:
                     sshd, resources,  sshd_config,
                     logs              firewall, fail2ban
```

### 1. Verifying Network Connectivity
From the jump host, I would use the following commands to determine if the host is reachable and if packets are being routed correctly:
```bash
# Basic ICMP check to see if the host is alive (assuming ICMP isn't blocked by SG)
ping -c 4 10.0.1.50

# If ping fails, trace the route to see where packets are dropping
traceroute 10.0.1.50
# or (preferred for continuous monitoring)
mtr 10.0.1.50
```

### 2. Checking if SSH Service is Running (and Accessible)
If network connectivity is confirmed, I need to check if the SSH port (TCP 22) is open and accepting connections:
```bash
# Test TCP connection to port 22
nc -zv 10.0.1.50 22

# To get more verbose output from the SSH client itself to see exactly where it hangs:
ssh -vvv user@10.0.1.50
```

### 3. SSH is Running but Still Can't Connect (Potential Issues)
If port 22 is open but connection times out or is actively refused, the potential issues are:

| Possible Cause | Diagnostic Command | Resolution |
|---|---|---|
| **iptables/nftables blocking** | `sudo nft list ruleset` or `sudo iptables -S` | Flush offending rules |
| **TCP Wrappers** | `cat /etc/hosts.deny` | Remove deny entries for sshd |
| **sshd_config restrictions** | `sudo grep -E '^(ListenAddress\|AllowUsers\|DenyUsers\|PasswordAuthentication\|PubkeyAuthentication)' /etc/ssh/sshd_config` | Fix config and `systemctl restart sshd` |
| **Wrong file permissions** | `ls -ld ~/.ssh && ls -l ~/.ssh/authorized_keys` | Fix to `700` / `600` |
| **Fail2ban / PAM lockout** | `sudo fail2ban-client status sshd` | `sudo fail2ban-client set sshd unbanip <ip>` |

*Note: Since standard SSH is failing, I would bypass SSH entirely using **AWS Systems Manager (SSM) Session Manager** or the **EC2 Serial Console** to gain shell access and investigate.*

### 4. Checking CPU, Memory, and Disk Usage
Once logged into the server (via SSM or serial console), I would run:
```bash
uptime                                    # Load average vs CPU count
free -h                                   # Memory overview
df -hT                                    # Filesystem usage with type
df -i                                     # Inode usage (can cause failures even with free disk)
ps -eo pid,comm,%cpu,%mem --sort=-%cpu | head -15   # Top CPU consumers
ps -eo pid,comm,%cpu,%mem --sort=-%mem | head -15   # Top memory consumers
iostat -xz 1 3                            # Disk I/O (needs sysstat)
```

### 5. Checking Recent System Logs for Errors
To identify what caused the unresponsiveness:
```bash
# General system logs (systemd-journald)
journalctl -xe --since "-30 min" --no-pager
journalctl -u sshd.service --since "1 hour ago"

# Kernel logs (especially for Out-of-Memory (OOM) killer events)
dmesg -T | tail -n 50
grep -i "out of memory" /var/log/syslog   # Debian/Ubuntu
grep -i "out of memory" /var/log/messages # RHEL/CentOS

# Authentication logs (if there were login failures)
tail -100 /var/log/auth.log     # Debian/Ubuntu
tail -100 /var/log/secure       # RHEL/CentOS
```

### Prevention Recommendations
For TechKraft's engineering team, I would implement:
1. **AWS Systems Manager Agent** on all instances – ensures out-of-band access even when SSH fails.
2. **CloudWatch Agent** with alarms on CPU > 85%, Memory > 90%, Disk > 80%.
3. **SNS notifications** to `ops@techkraft.com` when alarms trigger.
4. **EC2 Instance Connect** as a secure, auditable alternative to long-lived SSH keys.
