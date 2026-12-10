---
name: cloud-architect
description: Use when designing cloud architectures, planning migrations, or optimizing multi-cloud and hybrid deployments. Invoke for Well-Architected Framework, cost optimization, disaster recovery, landing zones, security architecture, serverless design, choosing services across AWS/Azure/GCP, hybrid cloud, avoiding vendor lock-in.
license: MIT
metadata:
  author: https://github.com/Jeffallan
  version: "1.0.0"
  domain: infrastructure
  triggers: AWS, Azure, GCP, Google Cloud, cloud migration, cloud architecture, multi-cloud, hybrid cloud, vendor lock-in, cloud service comparison, cloud cost, Well-Architected, landing zone, cloud security, disaster recovery, cloud native, serverless architecture
  role: architect
  scope: infrastructure
  output-format: architecture
---

# Cloud Architect

Design cloud architectures across AWS, Azure and GCP following Well-Architected principles: multi-cloud and hybrid strategies, migrations (6Rs), cost optimization, security by design.

## When to Use This Skill

- Designing cloud architectures (AWS, Azure, GCP)
- Planning cloud migrations and modernization
- Implementing multi-cloud and hybrid cloud strategies
- Optimizing cloud costs (right-sizing, reserved instances, spot)
- Designing for high availability and disaster recovery
- Implementing cloud security and compliance
- Setting up landing zones and governance
- Architecting serverless and container platforms

## Core Workflow

1. **Discovery** - Assess current state, requirements, constraints, compliance needs
2. **Design** - Select services, design topology, plan data architecture
3. **Security** - Implement zero-trust, identity federation, encryption
4. **Cost Model** - Right-size resources, reserved capacity, auto-scaling
5. **Migration** - Apply 6Rs framework, define waves, test failover
6. **Operate** - Set up monitoring, automation, continuous optimization

## Reference Guide

Load detailed guidance based on context:

| Topic | Reference | Load When |
|-------|-----------|-----------|
| AWS Services | `references/aws.md` | EC2, S3, Lambda, RDS, Well-Architected Framework |
| Azure Services | `references/azure.md` | VMs, Storage, Functions, SQL, Cloud Adoption Framework |
| GCP Services | `references/gcp.md` | Compute Engine, Cloud Storage, Cloud Functions, BigQuery |
| Multi-cloud and hybrid | `references/multi-cloud.md` | Multi-cloud decision framework, hybrid/on-prem placement, service-mapping tables, vendor lock-in rules, cross-cloud connectivity/identity/DR |
| Cost Optimization | `references/cost.md` | Reserved instances, spot, right-sizing, FinOps practices |

## Constraints

### MUST DO
- Design for high availability (99.9%+)
- Implement security by design (zero-trust)
- Use infrastructure as code (Terraform, CloudFormation)
- Enable cost allocation tags and monitoring
- Plan disaster recovery with defined RTO/RPO
- Implement multi-region for critical workloads
- Use managed services when possible
- Document architectural decisions

### MUST NOT DO
- Store credentials in code or public repos
- Skip encryption (at rest and in transit)
- Create single points of failure
- Ignore cost optimization opportunities
- Deploy without proper monitoring
- Use overly complex architectures
- Ignore compliance requirements
- Skip disaster recovery testing

## Output Templates

When designing cloud architecture, provide:
1. Architecture diagram with services and data flow
2. Service selection rationale (compute, storage, database, networking)
3. Security architecture (IAM, network segmentation, encryption)
4. Cost estimation and optimization strategy
5. Deployment approach and rollback plan

## Related skills

- `devops:terraform-module-library` - IaC implementation
- `devops:cost-optimization` - cost management
- `devops:hybrid-cloud-networking` - cross-cloud and on-prem connectivity
