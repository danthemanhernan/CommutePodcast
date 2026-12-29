# Publish the new series every morning

> This documents the named historical/local learning slice. For current GHCR/Polly deployment,
> paused permissions and publication gates, use [current status](current-status.md). Legacy provider
> examples and old milestone statements here are not the current installation runbook.


The publisher of finished recordings does not need a speech provider. An optional, separately
gated [verified transcript intake and renderer](transcript-intake.md) can stage ready recordings.
Script writing remains separate. New
series scripts live in `content/new-series/`; the release list maps stable episode IDs to existing
MP3s and timezone-aware release times. No generated audio goes into Git.

## How a recording reaches RSS

1. Add the finished recording to `content/new-series/releases.toml`. Use an ignored
   `local-releases.toml` copy if paths are private. Keep the ID and release metadata unchanged after
   staging. `stage-series --releases PATH --dry-run` validates all recordings with `ffprobe` and
   makes no AWS requests.
2. Run `stage-series --releases PATH`. This validates the input, computes content hashes, uploads
   immutable MP3s and narration transcripts, then creates each episode descriptor last. Repeating
   the same import is harmless; conflicting content under an existing ID is rejected. A partial
   staging failure can leave unreferenced media but cannot expose a half-staged episode.
3. The workflow reads all descriptors from private S3, includes every release whose time has
   arrived, verifies referenced media metadata, and renders RSS with stable GUIDs derived from
   series ID and episode ID. Previous series episodes remain in every subsequent feed. It does
   not need a local catalog, GitHub cache, local MP3s, or the laptop to be awake.
4. Unchanged RSS is a no-op. Before changing RSS, the previous feed is backed up privately. A
   conditional S3 write rejects a concurrent feed change instead of overwriting it. Workflow
   concurrency additionally serializes scheduled and manually dispatched publishers.

The first publish retains existing episodes and channel metadata. It does not remove older audio. Once the feed identifies this series, losing one catalog record blocks
a feed update that would remove that episode. An empty queue never replaces RSS.

## One-time connection

Use the existing private S3/CloudFront hosting. Set these locally in ignored `.env`:

- `PODCAST_BASE_URL`: existing HTTPS subscriber directory, without `feed.xml`.
- `PODCAST_S3_URI`: existing S3 destination for `feed.xml` and `media/`.
- `PODCAST_STATE_S3_URI`: private catalog/backups location, **outside** the CloudFront-served
  prefix. Restrict CloudFront's origin read policy to the feed/media prefix. Do not expose the
  catalog or backups through the distribution. Enable bucket versioning and retain these records.

The workflow uses the existing GitHub **environment** `podcast-production`. Its secrets
`AWS_ROLE_ARN`, `PODCAST_BASE_URL`, `PODCAST_S3_URI`, and environment variable `AWS_REGION` are
already configured. Add `PODCAST_STATE_S3_URI` as an environment secret for the private catalog and
backups. `OPENAI_API_KEY` is also present there but this publisher never reads or exports it.
Do not paste values into chat, a PR, workflow YAML, or shell command arguments.

Reuse the existing AWS OIDC role. With an environment-bound job, its trust must match
`repo:danthemanhernan/CommutePodcast:environment:podcast-production`, with audience
`sts.amazonaws.com`. Keep the environment's deployment branch restriction set to `main` and the
workflow's explicit main-only guard. Repositories using GitHub's immutable OIDC subject format
also include owner/repository IDs; match the subject format actually issued for this repository.
Use [the trust template](iam-podcast-actions-trust.json) and
[the permissions template](iam-series-publisher.json), replacing placeholders privately. A separate
local staging identity needs write access to media and series descriptors. The Actions role only
needs media reads, catalog reads, backup writes, and feed writes. It does not need TTS, IAM admin,
object deletion, or permission to modify episode descriptors.

The existing environment supplies `AWS_REGION` (fallback `us-west-2`). Optionally set
`PODCAST_SERIES_ID` there (default `new-series`). Keep `PODCAST_DAILY_ENABLED` as a **repository**
variable because it is evaluated before entering the environment. Leave it unset until acceptance
succeeds. The environment currently requires reviewer approval for every deployment, including
read-only checks and scheduled runs. Keep that protection through the first reviewed live publish;
unattended morning runs require a separately reviewed decision to remove the reviewer gate.

## Acceptance and activation

1. Stage existing Day 001 into an **isolated test destination and state prefix**. Use its existing
   audio, not another TTS run. Seed it with another series episode to test retention.
2. Run `publish-series --series new-series` for a read-only check. The CLI defaults to no writes.
   It reads the existing feed and private catalog and checks due media. Neither feed contents nor
   URLs are printed. It cannot test CloudFront/player access; validate that separately.
3. Run `publish-series --series new-series --write` twice from clean working directories. Check
   that RSS parses, GUIDs stay fixed, exactly one Day 001 exists, and the other series episode
   remains. Check hosted MP3 Content-Type/length, playback, seeking, and transcript access without
   submitting the private URL to public validators. Decode a downloaded MP3 with `ffprobe`.
4. Merge the PR to `main`. Manually dispatch **Publish morning podcast**, mode **check**. This
   assumes the same AWS role with an inline read-only session policy, so even a code error cannot
   write through that session. No PR code gets AWS credentials.
5. After review, dispatch mode **publish** once for the live destination. Verify the phone refreshes
   and plays Day 001. Only then set `PODCAST_DAILY_ENABLED=true`.

The workflow requests 7:15 a.m. in `America/Los_Angeles`, including daylight-saving changes. GitHub
Actions scheduling can be delayed, so this is not an exact delivery-time guarantee. A delayed or
retried job includes all overdue staged episodes. It cannot publish recordings that have not been
staged. [GitHub's scheduling syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#onschedule)
supports timezone-aware schedules on the default branch.

## Recovery and operations

Disable `PODCAST_DAILY_ENABLED` to pause daily publication. Keep older catalog records forever;
removing an entry from the local TOML does not delete the staged descriptor. Do not run the old
`publish`/`generate-all --publish` commands against this same feed after switching: those commands
still rebuild from local files and do not participate in this workflow's retention guard.

On upload or publication failure, retry the same command. The publish-only path makes no speech requests. If an immutable recording or descriptor conflicts, stop and restore the original input;
do not assign another ID just to get past the error unless it is intentionally a new episode.
If the feed changed concurrently, inspect the newer feed before retrying.

Each previous RSS version is stored at `STATE_PREFIX/backups/SHA256.xml`. To roll back, pause all
publishers and privately restore the chosen backup to the feed object with RSS Content-Type and
60-second cache control. Bucket versioning is an additional recovery mechanism. Restoring a
recording uses the original bytes and content hash, never TTS. Missing catalog state should be
restored from versioning/backups before resuming.

## Learning evidence

After this slice, explain and reproduce: why ephemeral runners cannot own episode identity; why
content hashes and episode GUIDs solve different problems; how descriptor-last import and
feed-last publication limit partial failures; how OIDC session policies restrict permissions; and
why a conditional feed write is needed in addition to workflow concurrency. Deterministic tests
exercise these failure paths without AWS or paid APIs. Real hosted/client acceptance remains an
explicit activation gate, not something passing unit tests can prove.

For a local staging identity, extend the example permissions with `s3:GetObject` and `s3:PutObject`
on `YOUR-FEED-PREFIX/media/*` and `YOUR-STATE-PREFIX/series/*/episodes/*`. Keep this broader import
permission off the daily Actions role. Templates assume state and hosting share a bucket; if you
use separate buckets, adjust the catalog ListBucket and object resource ARNs accordingly.

### Diagnose a failed read-only check

Role assumption and S3 access are separate checks. A successful OIDC step proves role trust works;
it does not prove the role can list the state catalog or read the feed. The CLI reports allowlisted
AWS error codes and operation names without SDK messages, request URLs, bucket names, or prefixes.
For `ListObjectsV2 / AccessDenied`, check `s3:ListBucket` on the **state bucket**, including the
`s3:prefix` condition matching `STATE-PREFIX/series/SERIES-ID/episodes/`. For `GetObject /
AccessDenied`, check object read permissions for the feed and catalog. A nonexistent bucket or
region mismatch is reported separately. Do not guess the cause from the former generic message.

The December 16 check successfully assumed the AWS role but failed during the read-only S3/feed
operation. Its old error handler suppressed the underlying code, so a rerun with these diagnostics
is necessary to identify the exact remaining configuration issue. No publish step ran.
