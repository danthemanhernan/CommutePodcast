# 0023: Publish reusable worker code through public GHCR

Accepted. Use public GHCR for code-only images and keep ECS/Fargate as the AWS runtime. Pin each
deployment by digest and record its source revision. Publish only after source and offline
container checks, using a temporary GitHub Actions package token. AWS pulls anonymously.

This removes a per-installer ECR repository, ECR pull IAM grants and private-registry credentials.
Private inputs/state and provider credentials remain installation-owned runtime concerns.
Existing ECR images are retained outside Terraform ownership for rollback, not deleted during
migration. Initial releases use native ARM64 to match the personal installation without a build
matrix. Registry availability remains a dependency when launching a new task. Public image
visibility is an explicit one-time package setting and must be verified anonymously.

See [publication and migration](../public-worker-image.md).
