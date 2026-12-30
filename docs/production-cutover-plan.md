# Proposed production publisher handoff

Status: **proposed; not applied**. Preparing this document authorizes no deployment, permission
change, task launch, feed write, narration, scheduling or episode replacement. The current worker
still rejects production destinations and has private-prefix S3 reads only.

## Approval summary

- Hand over **publishing authority**, keeping the same subscription and all 72 entries.
- Reuse the six existing production catalog records; do not promote test IDs or replace Day 001.
- Verify AWS read-only first, retire/fence GitHub second, then allow narrow AWS RSS updates.
- First authorized run is a no-op; narration and scheduling stay paused.
- Roll back by removing AWS writes before restoring GitHub writes. No data rollback by default.

## What “single writer” means

One application publisher has authority to update the production RSS feed at a time:

`GitHub writer → neither application writer → AWS writer`

The middle interval is intentional. S3/CloudFront continue serving existing files while both
publishers are stopped. Listeners retain their existing subscription and can play old episodes.
GitHub Actions keeps checking code and building public GHCR images; only its legacy production
publishing workflow is retired. Administrative access remains a trusted recovery capability, not
another approved publishing process.

## Verified baseline

A read-only review found 72 production items with 72 unique GUIDs. The existing feed's series
identity matches the production `new-series` catalog. That private catalog has six due descriptors,
including Day 001, already represented in the feed. The remaining historical entries must remain
in RSS unchanged; they do not need to be re-imported into a new catalog.

The owner-approved Polly recording differs from the currently published Day 001 recording. It is
an alternate recording of an existing lesson, not automatically a new production episode. This
handoff will neither replace that audio nor publish a duplicate. The test series/catalog/URLs are
not promoted into production. Existing production series ID, episode IDs, GUIDs, titles, release
dates, enclosure URLs/lengths/types, transcript links and show metadata stay authoritative.

The existing render/merge functions produced a no-change preview from those six descriptors.
All 72 item XML structures and channel metadata are retained. Read-only S3 checks of the due
catalog's media passed. The proposed first handoff candidate is an exact copy of current RSS;
no rewrite is necessary. The feed, paused speech policy and ledger remained unchanged during review.
The reviewed GitHub workflow is still enabled for manual use, its daily/render flags are off,
and no publisher runs or worker tasks were active at inventory time. Refresh these observations
before execution; saved evidence is not a lock on future changes.

## Minimal proposed implementation

Reuse the existing `publish_series` engine against the **same production catalog and destination**.
Add an explicit, protected production entry to the cloud CLI; keep the test-only `publish-job`
restriction intact. The production entry defaults to read-only, requires an existing feed and
configured production series, and uses an explicit write opt-in. Do not open the generic local
CLI commands to ECS or use command-line destination overrides as the production guard.

Before any live change, implement and offline-test that guard and its disabled-by-default Terraform
configuration. Bind the reviewed release, destination, series and baseline/catalog snapshot to the
manual handoff. A changed baseline, changed catalog or unexpected episode addition stops the run
for review. This is an execution/change specification, **not an already-generated Terraform apply plan**.
The current image needs that small guarded extension before production execution.

No new bucket, distribution, registry, ECS service, queue, database, scheduler, lock service or
application role is needed. Expected AWS changes are the tested task-definition revision, scoped
application-role policy, and one small inline deny policy on the existing legacy publisher role.
If the fence is managed in the personal Terraform root, it adds one configuration object (23 → 24),
not a running service. Preserve the existing hosting/network/execution-role configuration.

## Proposed permission changes

| Identity | Proposed handoff access | Explicit exclusions |
|---|---|---|
| Existing GitHub publisher role | Keep existing managed policies/trust for rollback; add one inline deny of object writes in this installation's bucket | Cannot publish or write private artifacts while fenced; no shared managed-policy editing |
| AWS application role, preflight | Existing private reads plus production feed/media reads and narrowly scoped listing | No production write during preflight |
| AWS application role, after retirement gate | Above reads; conditional update of the exact existing `feed.xml`; immutable private RSS backups | No feed creation, media/catalog/source/ledger/policy/narration writes; no deletion, Polly, secret or CDN administration |
| ECS execution role | Existing log-delivery permissions | Unchanged; no narration key injection |

The new publisher may update RSS only with `IfMatch` for the version it read. Backups use
`IfNoneMatch=*`. A missing production feed fails closed. Media are already staged for this
handoff, so no production media-write permission is needed. Future new-episode staging needs its
own reviewed extension; this handoff does not authorize uploading or replacing a recording.

The legacy role currently has two attached managed policies. Adding a bucket-scoped deny to that
role is a small reversible fence and avoids editing policies that might also be used elsewhere.
Record the original trust/policy attachments privately and verify the fence before granting the
new writer. Workflow disabling alone is not the entire retirement gate. The proposed policies passed 11 AWS
IAM simulation cases, including old-writer denial, conditional new RSS/backup access, and denial
of unconditional creation, audio replacement, ledger writes, deletion and synthesis. Simulation
does not attach policies or establish that live handoff permissions have been changed.

## Execution after approval — in this order

1. **Refresh and pin the baseline.** Re-read RSS/ETag, the 72-item identity map, all six descriptors,
   image/source identity, paused controls, IAM and workflow/run state. Save private protected
   backups. Stop on drift; do not regenerate IDs from local filenames or rebuild the feed from MP3s.
2. **Verify the new path read-only.** Deploy only the reviewed production guard/read permissions,
   retaining all write/synthesis flags off. Run one finite read-only Fargate check. Expect six due
   records, all 72 existing entries retained, no additions, and no candidate change. Require exit 0
   and STOPPED. The current writer may remain authorized during this read-only phase.
3. **Retire the old writer.** Disable only the legacy publish workflow, keep daily/render flags off,
   and drain every running/queued publication or render run. Add its role's write-deny fence.
   Verify effective denial and allow IAM changes to propagate. CI/image publication stays available.
4. **Authorize only AWS publication.** After old-writer denial is verified, apply only the narrow
   conditional RSS/backup grant to the application role. Check the exact Terraform plan; hosting,
   media, source inputs, speech permissions, policy and ledger must be unchanged. Narration and
   isolated-test write grants stay off. There must be no interval with both application writers enabled.
5. **Run one manual no-op handoff.** Use the production series/catalog, not acceptance descriptors.
   Pin the approved baseline and refuse an unexpected diff. Expect `updated=false`, 72 unchanged
   items, identical GUIDs/URLs/item metadata and identical RSS bytes/ETag. Do not force an RSS write
   just to demonstrate authority—the real first-write behavior already passed in an isolated feed.
   Verify normal HTTPS playback/ranges, task completion, no active tasks and a no-drift plan.
6. **Record the authority and stay manual.** Keep the old writer fenced and disabled; retain its
   reviewed rollback materials. AWS is the sole authorized application publisher for future approved
   manual releases. Keep narration paused and scheduling disabled. A specific new production
   episode or replacement recording requires a separately reviewed candidate, not this handoff.

One trusted operator launches one publisher task at a time and records its task identity/client
token. Reuse that identity when checking an uncertain launch; do not blindly submit another task.
This operational serialization plus conditional RSS writes is enough for the current personal
scale. A task-list check or an idempotency token is not a global distributed lock or permanent
exactly-once guarantee. Multiple independent launchers/unattended scheduling remain a later gate.

## Acceptance gates

- Same production URL, distribution, S3 prefix and canonical private catalog.
- Same 72 GUIDs and existing item XML, show metadata, enclosure and transcript URLs.
- No production media replacement, no Day 001 duplication, no test identity promotion.
- First handoff is a byte-identical no-op; no unexpected descriptor/ETag drift.
- Legacy workflow stopped/disabled and its role denied before AWS write access.
- Speech policy/ledger unchanged; no synthesis, new secret, scheduler or paid narration activation.
- Successful finite task, no active tasks, and only the reviewed Terraform changes.

## Rollback — reverse authority, preserve data

Stop/drain AWS publication first. Revoke its production-write grant and verify denial. Only then
remove the old role's deny fence and re-enable the legacy workflow for manual use; daily/render
flags remain off. Never re-enable the old writer while the new writer can still write.

A writer rollback does not restore stale RSS or delete audio/catalog/claims. If a later valid
release has added episodes, retain them. A data repair requires a separate comparison/review and
conditional restore against the current ETag, with both writers stopped. The initial handoff is a
no-op, so it needs no data rollback.

## What approval covers

Review approval should cover this ordered application-authority handoff and its bounded permissions,
including a finite read-only/no-op AWS acceptance task. It does not approve narration, spending-policy
changes, a new production episode, replacement of Day 001, scheduling or a different feed URL.
Unexpected implementation/plan differences stop before application. Private baseline and proposed
policy JSON are held in the installation's ignored review folder; no live apply script is provided.

[Current status](current-status.md) · [AWS publishing](cloud-publication.md) ·
[ECS and Fargate explained](ecs-fargate.md)
