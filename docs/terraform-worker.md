# Terraform: the minimal personal worker and hosting

[Current installation](current-status.md) · [Hosting adoption](terraform-hosting.md) ·
[Public image](public-worker-image.md)

Terraform configuration is HCL (`.tf`), a description of desired resources. The Terraform CLI runs
that description through the AWS provider, compares it with state/live AWS and proposes a plan.
`apply` executes an approved plan. Therefore the CLI must be installed wherever you run deployment:
your computer, a CI runner or a managed Terraform service. It is not needed inside the podcast
image, and AWS resources keep running after the CLI exits. It is not merely a YAML file format.

## What this root manages today

| Group | Objects | Purpose |
|---|---:|---|
| Hosting | 8 | S3 bucket, versioning, public-access block, encryption, ownership controls and bucket policy; CloudFront OAC and distribution |
| Compute and logs | 2 | ECS cluster and 14-day CloudWatch log group |
| Roles and inline policies | 4 | Separate ECS execution and application task identities/permissions |
| Network | 8 | VPC, internet gateway, public subnet, route table/route/association, security group and HTTPS egress rule |
| Task recipe | 1 | Digest-pinned ARM64 Fargate task definition |
| **Total** | **23** | Configuration objects, not 23 running services |

The old ECR repository was forgotten with `destroy=false`, retaining rollback images outside
Terraform ownership. New installations use public GHCR; execution-role registry grants are gone.
The existing WAF rules, legacy GitHub publisher IAM/OIDC and ECS service-linked identity are outside
this root. WAF remains associated by reference. No queue/database/scheduler/NAT/load balancer is added.

## Files and dependencies

- [main.tf](../infra/personal/main.tf) defines the worker/network/role resources.
- [hosting.tf](../infra/personal/hosting.tf) defines the preserved or new hosting baseline.
- [variables.tf](../infra/personal/variables.tf) declares installation inputs and guards.
- [outputs.tf](../infra/personal/outputs.tf) returns task/network/hosting identities for launchers.
- [The root README](../infra/personal/README.md) describes setup and the exact reviewed commands.

References create dependencies: the task uses roles/logs/image; task launch uses the subnet and
security group. `image_digest=null` allows foundation review before registering a real image.
Private input values, plans, state and backups must remain outside Git. The current installation
uses local state with protected backups; use reviewed locked remote state before shared/CI apply.
State maps Terraform addresses to real AWS objects; deleting state does not delete resources.

## Review and deploy in order

1. Sign in to the installation's AWS profile. Inspect hosting read-only before adopting it.
2. Install Terraform locally (or choose another reviewed execution host), run `init` and `validate`.
3. Supply private installation inputs and the existing state path. For existing hosting, use native
   imports and require no unexpected hosting updates/replacements. Preserve the distribution URL.
4. Run `plan`, review every change and back up state. Apply only the reviewed saved plan. Terraform
   apply is not an atomic transaction; retain state and inspect a partial failure before retrying.
5. Pin a tested public GHCR ARM64 registry digest and source revision. Review the task replacement,
   apply, run an isolated no-spend task and verify exit, STOPPED status, logs and no active tasks.
6. Run a fresh no-change plan and verify the existing RSS/media. Do not infer paid authorization
   from successful deployment. The current deployed release and completed gates are in current status.

The image workflow builds/checks/publishes software; it does not deploy AWS infrastructure or fetch
private content. An operator launches finite jobs. Each task uses 0.5 vCPU / 1 GiB, a non-root user,
read-only root and writable `/work`. No inbound rules or service listener exist. Public IPv4 enables
outbound HTTPS without a standing NAT gateway; it is not an inbound-access grant or a domain allowlist.

## Permission and cost choices

Execution role: scoped log stream/event delivery, plus only explicitly selected future secret ARNs.
Application role: private S3 List/Get by default. Reviewed temporary render writes are limited to
immutable narration state and conditional ledger updates; owner policy and delivery writes are
excluded. Polly synthesis is an independent regional grant requiring render writes. Built-in voices
use `Resource=*`; application config/policy enforce the selected engine. The render and Polly flags are off. A separate off-by-default isolated publishing flag can add
conditional acceptance media/catalog/feed writes, mutually exclusive with narration grants. It
was tested and removed again; the application role is back to private reads.

Pay for finite Fargate duration, temporary public IPv4, logs, S3/CloudFront usage and approved speech.
There is no always-running worker or NAT charge. Synthesis allocations are not invoice guarantees.
Historical price estimates require refreshing before a new cost decision; see provider pricing.

## Recovery and retirement

Preserve the prior task recipe/image and state backups. Rollback to old ECR would also require its
old pull grants, so it is not just changing a digest. Stop tasks/launchers before retirement. Review
a worker-only removal plan; hosting has lifecycle destruction guards while declarations remain.
Do not remove declarations/state casually or delete recordings, claims, the ledger or hosting to
reset a worker. The [older ECR exercise](history/terraform-ecr-foundation.md) is historical only.
