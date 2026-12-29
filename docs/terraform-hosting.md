# Adopt the working podcast hosting with Terraform

> Hosting adoption is complete and unchanged. [Current status](current-status.md) supersedes the
> original pre-apply snapshot below. Do not reuse an old saved plan; generate a fresh plan against
> current state. Public GHCR replaced ECR; there are 23 managed objects now.


## Deployment status — December 26, 2026

The owner-approved plan was applied: eight existing hosting objects imported, 15 worker-foundation objects added, zero updates/deletions. The subsequent task-definition registration and isolated Fargate test passed. A final no-change plan and read-only delivery checks confirmed the existing distribution/configuration, bucket policy/settings and 72-item feed stayed intact. See [deployment evidence](terraform-worker.md#verified-deployment-evidence--december-26-2026).

## One installation, one root

Use `infra/personal` for hosting and the finite worker. The pipeline remains approved script → worker → S3 → CloudFront → podcast app. This change adds Terraform ownership of the existing hosting, not another application service or a new delivery path. Keep the current production publisher until its later reviewed cutover.

The existing installation uses one S3 bucket with disjoint delivery/private-state prefixes, one CloudFront distribution, and one Origin Access Control (OAC). The distribution also references an existing WAF web ACL. Preserve that association by its private ARN; this root does not create or modify WAF rules. Fresh installations leave that optional reference empty. There is no bucket migration, feed rewrite, domain/URL change or CloudFront invalidation in the adoption procedure.

## What import means

A resource declaration describes desired settings. An import block tells Terraform which existing AWS object corresponds to that declaration. During **plan**, Terraform reads the existing object and compares it with the declaration. During **apply**, Terraform records the imported identity in state and can also perform any changes shown by that plan. Consequently, an import is safe to adopt only after reviewing its planned actions; import alone is not a promise of no changes.

For example, our bucket import uses the installation's private bucket-name input:

```hcl
import {
  for_each = local.import_hosting ? { podcast = var.podcast_bucket } : {}
  to       = aws_s3_bucket.podcast
  id       = each.value
}
```

`to` is Terraform's local address; `id` is the AWS identity already in use. The one-element map enables this import for an existing installation. For a new installation the map is empty and the same resource declaration creates a bucket. No command uploads, copies or manages individual recordings through Terraform.

## The eight existing objects to adopt

| Terraform address | What stays in place |
| --- | --- |
| `aws_s3_bucket.podcast` | Existing bucket name, region, tags and all objects. |
| `aws_s3_bucket_versioning.podcast` | Current versioning status. |
| `aws_s3_bucket_server_side_encryption_configuration.podcast` | Current SSE-S3 encryption configuration. |
| `aws_s3_bucket_public_access_block.podcast` | Current four public-access-block settings. |
| `aws_s3_bucket_ownership_controls.podcast` | Current ownership controls. |
| `aws_s3_bucket_policy.delivery` | Existing distribution-bound GetObject grant for the delivery prefix only. |
| `aws_cloudfront_origin_access_control.podcast` | Existing OAC identity and signing settings. |
| `aws_cloudfront_distribution.podcast` | Existing distribution identity, URL, origin, cache behavior, price class, tags and WAF association. |

The bucket configuration entries are separate Terraform resources because AWS exposes them as separate configuration APIs. They are not six buckets or additional runtime services.

The existing bucket is unversioned and its four Block Public Access flags are false. Adoption preserves those values; it does not silently apply new-install defaults. Its observed policy grants only CloudFront's selected distribution access to the delivery prefix, and BucketOwnerEnforced ownership disables ACL-based access. The private-state prefix remains outside the distribution grant. A fresh installation defaults to versioning enabled and all public-access blocks enabled. Any later hardening of an existing installation should be a clearly reviewed change rather than hidden inside adoption.

Current policy version/ID/SID, origin ID, OAC name/description, tags, cache policy and other supported differences are supplied as a small `hosting` input object. Private identifiers stay in the ignored installation input file. Worker tags are explicitly attached only to worker resources; no global default tags are imposed on imported hosting. There is no `ignore_changes` blanket hiding configuration differences.

## Acceptance gate before apply

The combined existing-installation plan must show:

```text
8 to import, 15 to add, 0 to change, 0 to destroy
```

The December 23, 2026 live plan met this gate: all eight imports individually have `no-op` actions, with no replacement paths. The bucket policy is structurally identical, and distribution identity/domain are unchanged. Read-only checks found the same 72-item feed at HTTP 200, audio range HTTP 206, the existing private canary at HTTP 403, and an unchanged S3 feed hash during preparation. No import had been applied at that preparation checkpoint; the approved deployment was completed December 26.

All subsequent adoption plans must meet the same gate. The 15 additions are the previously reviewed worker foundation. After image upload, a separate plan adds one task definition with the verified release digest.

The original worker-only foundation plan is superseded. Do not apply it. The historical pre-adoption saved plan was `hosting-adoption.tfplan`, generated with observed hosting inputs and the same explicit private local-state path. See [the deployment walkthrough](terraform-worker.md) for the exact init/plan/apply sequence, costs and storage precautions. No import or cloud write happens during plan; the first deployment apply would record imports and create the reviewed worker foundation together.

Stop if the plan proposes any hosting update, replacement, deletion, new bucket/distribution, unexpected worker permission or extra resource. Resolve the configuration mismatch and regenerate the plan. Before apply, recheck that the saved plan is current. After the approved apply, require a fresh no-change plan and verify the same feed URL, item identity, byte-range delivery and private-state boundary. Reading the feed before/after planning proves no feed rewrite by this preparation; it does not prove future apply behavior in advance.

Hosting blocks have `prevent_destroy = true`, and the bucket has `force_destroy = false`. These help prevent destructive plans while the declarations remain present; deleting the declarations also removes their lifecycle guards. A whole-installation destroy is not the worker cleanup procedure. Keep hosting declarations and state intact, and prepare a separately reviewed worker-only retirement plan when needed.

## Files and costs

- `hosting.tf`: bucket, its configuration/policy, CloudFront distribution and OAC.
- `imports.tf`: optional links to existing identities; incomplete import IDs are rejected before import reads.
- `hosting-variables.tf`: observed hosting settings, prefix separation and adoption inputs.
- `main.tf`: finite worker, network, roles and logs.
- `terraform.tfvars.example`: fictional fresh-install inputs, adoption disabled.

Terraform adoption itself creates no additional storage copy, CDN or firewall. Existing S3, CloudFront and WAF charges continue; this change does not claim they are free. The planned worker costs and their assumptions remain in the deployment walkthrough. No new standing service, NAT gateway, database, queue, load balancer or automated schedule is introduced.

`podcast_bucket` means the application's storage bucket. It is not the Terraform state backend. Terraform state still belongs in the protected local installation directory for this single-operator slice, with encrypted backups after state changes; use a separately reviewed versioned/locked S3 backend before shared or CI apply.

## What to explain afterward

Distinguish resource configuration from imported identity and from an S3 object. Explain why an eight-import plan still needs action-by-action review, how fresh-install defaults differ from preservation inputs, why the delivery policy excludes private state, why importing CloudFront does not change its URL, and how `prevent_destroy` differs from an absolute backup or deletion guarantee.

Reference: [HashiCorp's import workflow](https://developer.hashicorp.com/terraform/language/import).
