# Personal installation Terraform root

Start with [the hosting-adoption walkthrough](../../docs/terraform-hosting.md) and [the worker/deployment walkthrough](../../docs/terraform-worker.md). One root describes one shared S3 bucket, its configuration/delivery policy, one CloudFront distribution/OAC, and a finite Fargate worker foundation. No application database, queue, load balancer, always-running service or scheduler is introduced.

- `hosting.tf`: hosting resources and the delivery-only CloudFront grant.
- `imports.tf`: optional native adoption, disabled for fresh installations.
- `main.tf`: worker resources, network and roles.
- `hosting-variables.tf` / `variables.tf`: installation inputs.

For the existing installation, pass observed settings privately and require **8 imports, 15 additions, zero changes/deletions** before apply. This preserves current settings rather than silently applying new-install defaults. Hosting has destruction guards; recordings are not managed as Terraform objects. The existing WAF association is a reference; its rules/resource remain externally managed.

For a fresh installation, use `terraform.tfvars.example`, choose a globally unique bucket name and keep adoption disabled. New-install defaults enable S3 versioning and public access blocks. Actual inputs, plans and local state belong in a protected ignored installation directory with an explicit state path. `podcast_bucket` is the application storage bucket, not a Terraform remote-state backend.

`image_digest = null` creates no task definition. Set the digest of a tested public GHCR release. New installs create no ECR repository and require no registry credentials. Existing installs forget ECR ownership without deleting old images for rollback. The default task only checks scratch and prefix-scoped read-only S3 access. CI runs validation and offline tests without AWS deployment credentials; apply remains an explicitly reviewed installation action.

See [public image publication and migration](../../docs/public-worker-image.md) before changing an existing installation.
