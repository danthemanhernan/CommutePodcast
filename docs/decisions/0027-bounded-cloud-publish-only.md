# ADR 0027: reuse saved-audio staging in a bounded AWS publication command

Status: Accepted

Add one `publish-job` CLI entry point, defaulting to read-only saved-byte validation. An immutable,
hash-addressed private manifest identifies the already-approved MP3/transcript and release metadata.
The destination is supplied by deployment and restricted to acceptance prefixes. Reuse existing
staging/publication functions; never construct a speech provider or call the renderer.

Keep IAM publishing independent of render/synthesis controls. Temporarily allow only conditional
acceptance media/catalog/feed writes, leaving production and speech state untouched. Retain the
same finite task/image and existing roles; introduce no scheduler, service, database or queue.
Remove the temporary publishing grant after manual acceptance. Fresh-task retries reuse durable
objects and stable IDs; read-only preflight is not a remote permission or concurrent-update guarantee.
Production writer cutover remains a separate reviewed gate. See [the walkthrough](../cloud-publication.md).
