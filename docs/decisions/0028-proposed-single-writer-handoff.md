# ADR 0028: proposed single-writer production handoff

Status: Proposed — no activation approved or performed.

Reuse the existing production RSS, canonical series/catalog and media. The first handoff is a
no-op preserving 72 items and six canonical catalog records. Day 001 already exists; the Polly
acceptance recording is not automatically another episode or replacement. Do not promote test
identities, restage old recordings or rebuild historical GUIDs.

Prepare an explicit guarded production entry using the existing publisher. Disable/drain the old
GitHub workflow and fence that role's bucket writes before granting narrow conditional RSS and
backup writes to the AWS task role. CI/image building stays on GitHub. Reverse that order for
rollback: remove AWS writer authority before restoring the old publisher. Administrative recovery
remains trusted; this is one authorized application writer, not removal of owner access.

No new service, queue, database, lock service or schedule. Narration remains paused. Keep one manual
operator/active publisher, durable task identity and ETag preconditions. Approval is required before
any deployment, task launch or live authority change. See [the plan](../production-cutover-plan.md).
