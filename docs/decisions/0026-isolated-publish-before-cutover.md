# ADR 0026: separate saved-audio publication acceptance from production cutover

Status: Accepted

Use existing staging/publishing functions, an operator-controlled isolated destination and a
private catalog to validate the already-approved recording. Preserve the production feed and
speech policy/ledger. Reuse S3/CloudFront without provisioning another service or granting the
renderer delivery writes. Require immutable media, conditional RSS publication, repeat no-op,
HTTPS/range/transcript checks and before/after production equality.

The operator test proves delivery with saved bytes, not unattended cloud publication. Keep the
legacy production writer until a minimal AWS publish-only entry point and explicit single-writer
cutover are reviewed. Device listening remains a human gate. No new narration or schedule follows
from publication approval. See [the test walkthrough](../isolated-publication.md).
