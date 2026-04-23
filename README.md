# TechKraft Take-Home Assignment Solution

**Candidate**: Yash Pokharel
**Email**: yash.pokharel@gmail.com
**Phone**: +977 9843322320
**LinkedIn**: linkedin.com/in/yash-pokharel

## Overview

This repository contains my solutions for the TechKraft Senior DevOps/Infrastructure Engineer take-home assignment. My approach strongly focuses on production-readiness, security, and establishing robust platform engineering standards. Throughout the solutions, I've prioritized clarity and mentorship, ensuring that the rationale behind architectural decisions is accessible to junior and mid-level engineers.

### Assumptions Made
1. **AWS Environment**: Assume standard limits and IAM capabilities to deploy VPCs, ALB, ASG, RDS, etc. Assume SSM Session Manager is preferred over direct SSH.
2. **Team Familiarity**: Assumed that the team is transitioning to modern IaC and container orchestration, hence the emphasis on explaining *why* decisions are made, not just *what* they are.
3. **Network Constraints**: For the networking part (Part 5), assumed a significant portion of user traffic originates from Nepal, prioritizing low-latency routing strategies via AWS edge networks and nearest regions (e.g., ap-south-1).
4. **Current Setup**: Assuming the 10.0.1.50 server in Part 2 is an EC2 instance, though the approach is generic enough for Proxmox/on-prem environments as well.

### Time Spent on Each Section
- **Part 1 (Infrastructure Analysis)**: 25 minutes
- **Part 2 (Linux Troubleshooting & Docker)**: 25 minutes
- **Part 3 (Python Scripting)**: 30 minutes
- **Part 4 (Bash Scripting)**: 20 minutes
- **Part 5 (Network Architecture)**: 20 minutes
- **Part 6 (CI/CD Pipeline)**: 15 minutes
- **Bonus (Kubernetes)**: 15 minutes

## Tools/Versions Used
- **Terraform**: ~1.5.0
- **AWS CLI/Boto3**: Latest
- **Python**: 3.11/3.12
- **Docker**: 24+
- **Kubernetes**: 1.28+ (manifest compatibility)
- **Bash**: Standard GNU Coreutils

## Solution Summary
- **Part 1 (Terraform Analysis)**: Addressed critical security (plaintext secrets, SSH exposure) and architectural flaws (no private subnets, lack of ASG/ALB) with detailed explanations intended as learning points for the team.
- **Part 2 (Linux & Docker)**: Detailed a comprehensive OSI-model-based troubleshooting workflow and provided a secure, multi-stage Dockerfile optimized for Python 3.11.
- **Part 3 (Python Scripting)**: Developed a robust, production-ready `ec2_monitor.py` script utilizing Boto3 and CloudWatch, featuring strict error handling and type hints.
- **Part 4 (Bash Scripting)**: Created a fast and dependency-free Nginx log parser relying purely on standard Linux utilities (`awk`, `sed`, `sort`, `uniq`).
- **Part 5 (Network Architecture)**: Designed a resilient Route 53 DNS failover architecture, factoring in latency requirements for South Asia.
- **Part 6 (CI/CD Pipeline)**: Revamped the existing basic GitHub Actions workflow to include proper test stages, security scanning, manual approvals for production, and GitOps-style deployment principles.
- **Bonus (K8s)**: Authored a complete `deployment.yaml` including Service, HorizontalPodAutoscaler, readiness/liveness probes, and resource limits.
