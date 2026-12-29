# Personal installation Terraform root

Start with [the hosting-adoption walkthrough](../../docs/terraform-hosting.md) and [the worker/deployment walkthrough](../../docs/terraform-worker.md). One root describes one shared S3 bucket, its configuration/delivery policy, one CloudFront distribution/OAC, and a finite Fargate worker foundation. No application database, queue, load balancer, always-running service or scheduler is introduced.

- `hosting.tf`: hosting resources and the delivery-only CloudFront grant.
- `imports.tf`: optional native adoption, disabled for fresh installations.
- `main.tf`: worker resources, network and roles.
- `hosting-variables.tf` / `variables.tf`: installation inputs.

For a new adoption of existing hosting, pass observed settings privately and require **8 no-op hosting imports, 14 foundation additions, zero unexpected changes/deletions** (plus the task definition when its image is pinned) before apply. This preserves current settings rather than silently applying new-install defaults. Hosting has destruction guards; recordings are not managed as Terraform objects. The existing WAF association is a reference; its rules/resource remain externally managed.

For a fresh installation, use `terraform.tfvars.example`, choose a globally unique bucket name and keep adoption disabled. New-install defaults enable S3 versioning and public access blocks. Actual inputs, plans and local state belong in a protected ignored installation directory with an explicit state path. `podcast_bucket` is the application storage bucket, not a Terraform remote-state backend.

`image_digest = null` creates no task definition. Set the digest of a tested public GHCR release. New installs create no ECR repository and require no registry credentials. Existing installs forget ECR ownership without deleting old images for rollback. The default task only checks scratch and prefix-scoped read-only S3 access. CI runs validation and offline tests without AWS deployment credentials; apply remains an explicitly reviewed installation action.

See [public image publication and migration](../../docs/public-worker-image.md) before changing an existing installation.

The current installation already completed adoption and runs rc.3 from GHCR: 23 managed objects.
See [current status](../../docs/current-status.md). Both paid/render-write flags are false again.

For saved-audio cloud publishing, select `isolated_publish_id` and review the off-by-default
`enable_isolated_publish_writes` grant. Both speech/render-write flags must remain false.
Only acceptance media/catalog/feed writes are allowed; see [the command walkthrough](../../docs/cloud-publication.md).
