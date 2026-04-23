# Part 5: Network Architecture Design (Redundant DNS)

*Mentorship Note: As network engineers, we must eliminate Single Points of Failure (SPOF). Moving from a single Unbound EC2 instance to a globally distributed Anycast network like AWS Route 53 provides massive resilience and performance gains.*

## 1. Architecture Diagram

```text
                                       [ Users in Nepal & Globally ]
                                                    |
                                                    v
                                       ( AWS Route 53 Anycast DNS )
                                       /                          \
                                      /                            \
                        [ Route 53 Health Checker ]                 \
                                    |                                \
                        +-----------------------+              +-----------------------+
                        |   Primary Record      |              |   Secondary Record    |
                        |   (ap-south-1 Mumbai) |              |   (ap-southeast-1)    |
                        |   Type: A             |              |   Type: A             |
                        |   Routing: Failover   |              |   Routing: Failover   |
                        +-----------------------+              +-----------------------+
                                    |                                    |
                                    v                                    v
                          [ Primary ALB/App ]                 [ Secondary/Static S3 Failover ]
```

## 2. Key Components and Purposes
- **AWS Route 53**: Fully managed, highly available, and scalable cloud DNS web service. Replaces the single Unbound EC2 instance.
- **Hosted Zone**: Contains the DNS records for `techkraft.com`.
- **Failover Routing Policy**: Configured on Route 53 to route traffic to the primary resource when healthy, and to a secondary resource when the primary fails.
- **Route 53 Health Checks**: Constantly monitors the health of the primary endpoint (e.g., Application Load Balancer). It pings the `/health` endpoint from multiple global locations.
- **Primary Endpoint**: The main Application Load Balancer in the primary AWS Region (`ap-south-1` Mumbai).
- **Secondary Endpoint**: A cross-region ALB or an S3 bucket configured for static website hosting (acting as a "maintenance/sorry" page).

## 3. Failover Logic and Health Checks
1. Route 53 Health Checks are configured to request `http://<primary-alb>/health` every 10 seconds.
2. If the health check fails (e.g., 3 consecutive failures), Route 53 marks the Primary Record as **Unhealthy**.
3. The **Failover Routing Policy** automatically shifts DNS resolution to the Secondary Record.
4. Once the Primary endpoint recovers and passes the health checks, DNS resolution automatically reverts back to the Primary Record.

## 4. Latency Considerations for South Asia
To ensure the lowest possible latency for users based in Nepal:
- **Region Selection**: The primary infrastructure should be hosted in `ap-south-1` (Mumbai). Geographically and network-topology-wise, internet transit from Nepal (via Indian ISPs like Airtel/Tata) to Mumbai offers the lowest latency (typically 30-50ms) compared to `us-east-1` (which would be 200ms+).
- **DNS Anycast**: Route 53 uses an Anycast network. When a user in Nepal queries the DNS, the request is routed to the nearest AWS edge location (likely in India), ensuring DNS resolution itself takes only single-digit milliseconds.
- **Future Optimization**: We can implement AWS CloudFront in front of the ALB. CloudFront has edge locations globally (including India), caching static assets and terminating SSL closer to the user in Nepal.

## 5. Cost Estimates (Rough Monthly)
Replacing the `t3.medium` Unbound EC2 instance with Route 53 actually *saves* money and eliminates maintenance overhead.
- **Current Cost**: 1x `t3.medium` EC2 = ~$30/month + EBS volume ~$3/month = **~$33/month**.
- **Proposed Route 53 Cost**:
  - Hosted Zone: $0.50 / month
  - Queries: ~$0.40 per million queries
  - Health Checks: $0.50 per AWS endpoint health check (x3 for redundancy) = $1.50
  - **Total Estimated Cost**: **< $3.00 / month**
- **Net Impact**: 90% cost reduction, zero maintenance (no OS patching), and 99.99% SLA.

## 6. Implementation Timeline Estimate
- **Phase 1: Setup & Testing (Day 1)**
  - Provision Route 53 Hosted Zone via Terraform.
  - Create Health Checks and Failover records pointing to existing staging/test endpoints.
- **Phase 2: Data Migration (Day 2)**
  - Export zone file from Unbound and import into Route 53.
  - Lower TTL on existing Unbound DNS records to 300 seconds (5 mins).
- **Phase 3: Cutover (Day 3)**
  - Update the domain's Name Servers (NS) at the registrar to point to AWS Route 53.
  - Monitor traffic transition (typically propagates within 24-48 hours globally, but fast for local ISPs respecting TTL).
- **Phase 4: Decommission (Day 5)**
  - Terminate the Unbound EC2 instance.
