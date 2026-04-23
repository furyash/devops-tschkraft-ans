# Part 1: Infrastructure Analysis

## Context
The provided Terraform code reflects exactly the kinds of problems called out in the assignment and job description: manual infrastructure patterns, weak network segmentation, missing resilience, poor secret handling, and a lack of production safety rails. 

My review focuses on three critical areas:
1. Identifying security vulnerabilities.
2. Identifying architectural flaws that prevent reliability and scale.
3. Describing practical, phased changes to establish a production-ready baseline.

---

## 🚨 Security Issues

*Mentorship Note: Security in IaC must be proactive, not reactive. When writing Terraform, always assume the code is publicly readable and the deployed infrastructure is hostile by default.*

1. **Hardcoded Database Credentials**
   `password = "changeme123"` stores a production secret in plain text. This risks exposure through Git history, Terraform state, and CI logs.
   **Fix**: Use AWS Secrets Manager and generate high-entropy passwords dynamically:
   ```hcl
   resource "random_password" "db" { length = 24, special = true }
   resource "aws_secretsmanager_secret_version" "db" {
     secret_id     = aws_secretsmanager_secret.db.id
     secret_string = random_password.db.result
   }
   ```

2. **SSH is Open to the Internet**
   Port `22` is allowed from `0.0.0.0/0`, inviting brute-force and credential-stuffing attacks from the entire internet.
   **Fix**: Remove SSH ingress entirely. Adopt **AWS Systems Manager (SSM) Session Manager** for secure, auditable, IAM-controlled shell access without opening any inbound ports.

3. **No TLS/HTTPS Path Defined**
   The security group allows port `80` but there is no HTTPS listener or redirect. This encourages plaintext application access.
   **Fix**: Add an Application Load Balancer (ALB) with an ACM certificate for HTTPS (443) termination.

4. **Database and Web Tiers Share Security Groups**
   The RDS instance uses `vpc_security_group_ids = [aws_security_group.web.id]`. The database incorrectly inherits rules allowing ports 80 and 22 from the internet, violating the Principle of Least Privilege.
   **Fix**: Create a dedicated DB security group that only allows port `3306` ingress strictly from the Web Server security group.

5. **Security Group is Not Attached to EC2 Instances**
   `aws_security_group.web` is defined but never referenced in the `aws_instance.web` resource. The instances fall back to the default VPC security group. This is both a security risk and a correctness bug.

6. **Public IPs Assigned to Backend Servers**
   `map_public_ip_on_launch = true` places application hosts directly on the internet rather than shielding them behind a load balancer in private subnets.

7. **Overly Permissive Outbound Access**
   Allowing all egress to `0.0.0.0/0` increases the blast radius if an instance is compromised. Production workloads should constrain egress to known dependencies (e.g., via NAT Gateway and explicit NACLs).

8. **Missing RDS Encryption & Backups**
   There is no `storage_encrypted = true`, and `backup_retention_period = 0` disables automated backups entirely.
   **Fix**: Enable KMS encryption and set a minimum 7-day retention period for backups.

9. **Disabled Database Deletion Protection**
   `deletion_protection = false` and `skip_final_snapshot = true` make accidental database destruction (via `terraform destroy`) far too easy, with no recovery snapshot available.

10. **Missing S3 Baseline Protections**
    The `aws_s3_bucket.uploads` lacks server-side encryption, public access block configurations, and versioning.

11. **Hardcoded AMI and No IAM Instance Profile**
    Static AMIs drift behind patch baselines. Furthermore, the lack of an instance profile often forces teams to use long-lived static IAM credentials on the servers.

---

## 🏗️ Architectural Problems

*Mentorship Note: Good architecture scales automatically and survives failures. Hardcoding and single points of failure (SPOFs) are anti-patterns.*

1. **Only Public Subnets Exist**
   There is no private application tier and no private data tier. This is an inappropriate layout for production workloads.
   
2. **Incomplete VPC Routing**
   There is no Internet Gateway, Route Table, or Route Table Association. The subnets are labeled "public" but would fail to route traffic to the internet.

3. **Missing Load Balancer & Auto Scaling Group (ASG)**
   Three static instances are created (`count = 3`). If a host dies, Terraform will not replace it automatically until the next run. There is also no ALB for traffic distribution or health-based routing.
   **Fix**: Replace static instances with an `aws_launch_template` and an `aws_autoscaling_group` fronted by an ALB.

4. **Missing DB Subnet Group**
   There is no `aws_db_subnet_group`. The database is not properly placed into a dedicated private data tier, which may cause deployment failures.

5. **No Database High-Availability (HA) Strategy**
   The RDS instance lacks `multi_az = true`. A single-AZ database is a massive single point of failure.

6. **No Infrastructure State Strategy**
   There is no remote backend configured. For a team of 11 engineers, concurrent `terraform apply` executions will corrupt state. 
   **Fix**: Implement an S3 backend with DynamoDB state locking.

7. **Hardcoded Values & Lack of Reusability**
   Region, AZs, CIDRs, instance type, AMI, and bucket names are all hardcoded. This prevents the code from being promoted cleanly across Dev/Staging/Prod environments.

8. **Insufficient Operational Outputs & Observability**
   Only private IPs are output. Real-world stacks need ALB DNS names and DB endpoints. Furthermore, no CloudWatch alarms, VPC Flow Logs, or access logs are declared.

---

## 🚀 Changes for Production-Readiness (Phased Rollout)

### Phase 1: Immediate Risk Reduction (Week 1)
- **Secrets**: Move DB credentials out of plaintext to AWS Secrets Manager.
- **State**: Configure S3 remote backend with DynamoDB locking.
- **Security**: Fix SG attachments, remove public SSH, enable RDS backups, encryption, and deletion protection. Apply S3 public access blocks.

### Phase 2: Network and Compute Redesign (Weeks 2-3)
- **Network**: Rebuild the VPC into explicit multi-AZ tiers (Public for ALB/NAT, Private for App, Isolated for DB). Add IGW and NAT Gateways.
- **Compute**: Introduce ALB + ASG with a Launch Template. Move app instances into private subnets.
- **Database**: Implement `aws_db_subnet_group` and enable Multi-AZ for RDS.
- **Modularity**: Split the stack into reusable modules (`network`, `compute`, `database`) utilizing variables and `tfvars`.

### Phase 3: Observability and Team Enablement (Weeks 4-5)
- **Observability**: Implement VPC Flow Logs, ALB access logs, and CloudWatch alarms for CPU, 5xx rates, and database storage.
- **CI/CD**: Integrate `terraform plan` in GitHub Actions pull requests, requiring approval gates before `terraform apply`.

### Mentorship Approach
When onboarding the team of 11 engineers to this improved codebase, I would start by pair-programming on the **state migration** and **security group refactor**—these are high-impact, low-risk changes that build IaC confidence. Standardizing Terraform modules gives junior engineers safe defaults. The ultimate goal is to create reference patterns so engineers learn *why* the platform is designed this way, not just the syntax.
