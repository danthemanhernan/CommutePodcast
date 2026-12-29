# 0020 — Adopt hosting and worker in one personal Terraform root

> Partially superseded: [ADR 0023](0023-public-ghcr-worker.md) replaces ECR with public GHCR.
> Current state has 23 managed objects; the original counts/release procedure below record history.


Status: applied with owner authorization December 26, 2026. Hosting imports were no-ops; isolated Fargate acceptance and final no-change plan passed.

The owner requested S3/CloudFront ownership before worker deployment, while retaining a minimal, understandable personal installation. Extend the existing root and rename it to `infra/personal`. Do not split it into reusable modules, copy recordings, replace distributions or create a separate hosting stack. Keep the finite-worker/no-service decision from ADR 0019; supersede that ADR's exclusion of hosting ownership.

Represent one shared bucket, versioning, SSE-S3 encryption, public-access configuration, ownership controls and delivery policy; one CloudFront distribution and one OAC. Native import blocks are enabled only for existing-installation adoption with complete IDs. Existing WAF association is preserved by reference, without taking ownership of its rules or creating another firewall.

Match observed settings through private inputs. Do not apply global tags to existing hosting, change cache/price settings, enable versioning or alter public-access flags during import. Keep delivery/private prefixes disjoint and restrict the CloudFront policy to the selected distribution's delivery prefix. Fresh installations use the same declarations with imports disabled, versioning enabled and public access blocked by default.

Accept only a combined plan with eight no-op hosting imports, 15 reviewed worker additions, no updates and no deletion/replacement. A second pass pins the actual ECR digest in one new task definition. Plan is read-only; apply both records imports and executes any planned changes, so action inspection is mandatory. The earlier worker-only plan is superseded.

Protect hosting with lifecycle destruction guards and a non-force-delete bucket. These guards exist only while the declarations remain present. Preserve state and recordings during worker retirement; a whole-root destroy is intentionally rejected. Keep state private and migrate to locked versioned remote state before shared/CI apply. Existing publishing authority is unchanged until its later acceptance gate.

See [the hosting walkthrough](../terraform-hosting.md) and [deployment walkthrough](../terraform-worker.md).
