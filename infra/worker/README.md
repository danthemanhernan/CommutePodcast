# Personal worker Terraform root

Start with [the guided walkthrough](../../docs/terraform-worker.md). This root creates only a finite-worker foundation, reusing existing hosting by reference. It does not own S3/CloudFront resources or activate a production publisher.

Use `terraform.tfvars.example` for input shape. Keep actual inputs, plans and local state in a private ignored installation directory with an explicit state path. `image_digest = null` creates no task definition; set the verified ECR digest only after uploading a tested release. The default task only checks scratch and prefix-scoped read-only S3 access.

CI runs formatting, validation and offline Terraform tests. It has no AWS deployment credentials. Applying resources and launching a task require the installation's reviewed deployment procedure.
