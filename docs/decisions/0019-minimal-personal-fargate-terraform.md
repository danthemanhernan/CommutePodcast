# 0019 — Deploy a standalone personal worker with Terraform

> Partially superseded: [ADR 0023](0023-public-ghcr-worker.md) replaces ECR with public GHCR.
> Current state has 23 managed objects; the original counts/release procedure below record history.


Status: worker deployment/read-only acceptance verified December 26, 2026; hosting-ownership scope superseded by ADR 0020.

Use a small Terraform root in `infra/personal` to create ECR, ECS cluster/task definition, a 14-day log group, separate execution/task identities and a dedicated one-subnet network. Run finite Fargate jobs manually first, at 0.5 vCPU and 1 GiB on ARM64 with an actual release digest. Do not create an ECS service, scheduler, queue, database, NAT gateway, load balancer or hosted agent endpoint in this slice.

Reuse the current S3/CloudFront installation without claiming ownership of its resources. The app role has only prefix-scoped private-state ListBucket/GetObject. It cannot write or publish. Default execution is finite scratch/S3 acceptance without speech credentials. Existing secret ARN injection is supported without secret values in Terraform; no secret resource or speech key is required for acceptance. Keep the existing protected publisher until a later explicit single-authority cutover.

Each task uses an explicitly assigned temporary public IPv4 with no inbound security-group rules and TCP443 egress. This avoids NAT standing charges for intermittent personal use. It is not domain-restricted egress. The task runs non-root with a read-only root and an image-declared writable /work volume; temporary files live there. Volume ownership is tested locally and must pass actual Fargate acceptance.

Create the foundation with `image_digest = null`; push a tested image, verify its ECR digest/architecture and plan the single task definition afterward. A local Docker image ID is not a deployment digest. Review unexpected changes before apply. No unreviewed target-based partial apply is needed.

Initially one operator keeps explicit local state/backup paths under a protected ignored installation directory. Plans/state/inputs are private even without secret values. Before shared or CI apply, separately provision a private versioned S3 backend and migrate with native locking; keep it outside worker teardown. Terraform application is not transactional; preserve state after partial failures.

Task-level hard deadlines, paid-request enforcement, durable generation recovery, private input fetching and schedule/alerts remain later acceptance gates. A manual task has an operator stop-after-ten-minutes acceptance procedure, not a claimed infrastructure-enforced timeout. Review costs including IPv4, image retention, logging and account-level scanning settings before activation.

See [the Terraform walkthrough](../terraform-worker.md) for commands, components, cost assumptions, recovery and learning evidence.
