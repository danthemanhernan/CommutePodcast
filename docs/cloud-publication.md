# AWS publish-only command

The finite worker now supports `publish-job --job-key publication-jobs/HASH.json`.
Default behavior downloads and validates saved MP3/transcript bytes and runs ffprobe, without
remote writes. Add `--write` only for an explicitly approved isolated publication. There is no
speech option, provider construction, renderer call, source rewriting or automatic narration fallback.

## One path, existing components

1. The operator writes an immutable private manifest with the selected recording's hashes/lengths,
   original rendering namespace, episode metadata, show metadata, destination ID and engine revision.
   The canonical manifest hash names the job; changing its contents changes its identity.
2. The deployed task receives the exact acceptance S3/HTTPS destination from Terraform, not from
   manifest-supplied URLs. `delivery/acceptance/ID` and `state/acceptance/ID` stay separate. A job
   targeting another installation/release, production, or a mismatched destination fails closed.
3. The command reads only `finished.mp3` and `transcript.txt` in the selected private narration
   namespace. It verifies bounded lengths, SHA-256, UTF-8 text and actual MP3 validity before writes.
4. Existing staging code conditionally creates hash-named audio/transcript and a private descriptor;
   existing publication code reconstructs due RSS, retains entries, checks media, backs up previous
   RSS privately and writes RSS last with a precondition.
5. A clean task retry re-reads durable S3 state. Identical media/metadata are reused, and unchanged
   RSS is not rewritten. A failed RSS upload does not cause another speech call. Conflicting
   immutable metadata fails; uncertain publication is resolved by inspecting/retrying saved state.

## Minimal permissions

`isolated_publish_id` selects a literal acceptance directory. It defaults to null. The independent
`enable_isolated_publish_writes` flag defaults to false and requires both narration flags to be
false. Enabling it adds scoped delivery List/Get and conditional Put for only:

- acceptance media and transcripts;
- acceptance private episode descriptors and previous-feed backups;
- the exact acceptance `feed.xml`, with IfNoneMatch for creation or IfMatch for an update.

It adds no production-feed, owner-policy, ledger, narration-checkpoint, DeleteObject, Polly or
secret permissions. Existing private reads fetch saved input. The default task remains a finite
read-only deployment check; no scheduler, service, queue, database, registry or new role is created.
The existing inline policy's historical AWS name remains unchanged to avoid unnecessary churn.

For first-feed discovery, publication uses prefix-scoped listing before reading. A missing feed
therefore does not require a broad ListBucket grant just to distinguish missing from unauthorized.

## Acceptance and learning

Keep speech paused. Review the image/task/policy-only Terraform plan and preserve hosting settings.
Run one default preflight, one explicit isolated write and one fresh-task retry. Require exit 0,
STOPPED status, matching image digest and zero active tasks. Compare production RSS bytes/ETag and
speech policy/ledger before and after. Check HTTPS feed/transcript, byte-range audio and media hash.
Remove the temporary isolated write grant after acceptance; keep the command and saved artifacts.

The command intentionally rejects production destinations. Live cutover requires a separate
reviewed change, one publishing authority and preservation of existing GUIDs/media. Passing this
manual command does not enable a schedule or establish unattended automation.

Explain why registry, execution, narration and publication are separate responsibilities; why
saved bytes need verification; why object immutability differs from RSS compare-and-swap; and why
pause means stopping new synthesis rather than preventing publication of an approved recording.
See [current status](current-status.md) for deployed release and acceptance evidence.
