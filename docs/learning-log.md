# Learning log

> Current personal installation: [status](current-status.md).
> Older version maps and dated entries below are historical; queues/databases/MCP remain deferred.
> Steps 1–4 and isolated saved-audio publication passed. Production cutover/scheduling remain pending.


Use one entry per meaningful vertical slice. Keep answers short and concrete; link commits, test
output, manifests, diagrams, or screenshots as evidence.

## Entry template

### Date — version — topic

**What I built**

-

**What I can now explain**

-

**Evidence**

- Command or test:
- Artifact or commit:

**Failure or surprise**

-

**Decision and tradeoff**

- Decision:
- Benefit:
- Cost:
- Revisit when:

**Next experiment**

-

---

## 2026-08-22 — v0.2 — first playable episode

**What I built**

- A local Python pipeline that converted a technical Markdown script into a playable MP3 using
  OpenAI TTS and `ffmpeg`.

**What I can now explain**

- Complete after reading `docs/stage-01-local-pipeline.md` and tracing a real run.

**Evidence**

- The pilot episode generated successfully and sounded good during playback.
- The repository passed six tests and Ruff validation at the initial checkpoint.

**Failure or surprise**

- Add observations from the first listen: pacing, pronunciation, voice, transitions, and volume.

**Decision and tradeoff**

- Local-first generation gave the fastest feedback loop before paying the complexity cost of AWS.

**Next experiment**

- Force a two-chunk interruption and prove that completed chunks resume correctly.

---

## 2026-08-23 — v0.3 — explicit episode job state

**What I built**

- Added an `EpisodeJob` model with a small state machine: `planned`, `synthesizing`, `assembling`,
  `completed`, and `failed`.
- Updated the orchestrator to move through those states and include the final job state in the
  episode manifest.

**What I can now explain**

- A file existing on disk is not the same thing as a job having an explicitly known state.
- A state machine makes valid progress and invalid jumps visible to both code and tests.
- This first slice records final state; it does not yet persist state after an abrupt process exit.

**Evidence**

- Command: `UV_CACHE_DIR=/tmp/commute-podcast-uv-cache make check`
- Result: Ruff passed, 8 tests passed, `plan` and dry-run completed successfully.
- Tests: `tests/test_episode.py` covers the valid lifecycle and invalid transition.

**Failure or surprise**

- The default `uv` cache location was outside the writable workspace in this environment, so the
  check needed a temporary `UV_CACHE_DIR`.

**Decision and tradeoff**

- Decision: Keep the state machine in a small domain model and let the orchestrator own transitions.
- Benefit: Later logging, retries, and cloud job records have a stable vocabulary.
- Cost: The manifest is still written only at the end of the run.
- Revisit when: Incremental persistence and atomic audio validation are implemented.

**Next experiment**

- Persist state transitions incrementally and validate each audio part before treating it as complete.

---

## 2026-08-23 — v0.3 — local pipeline hardening

**What I built**

- Separated planning, synthesis, assembly, and publication into explicit functions.
- Added JSON logs, bounded transient retries, atomic audio replacement, `ffprobe` validation, cost
  metadata, pronunciation replacements, and an opt-in real-API test.

**What I can now explain**

- A retry belongs around the provider operation, while atomic replacement protects the artifact
  boundary.
- Estimated cost can be calculated locally, but actual cost requires usage data from the provider.
- A validation command is a cheap local quality gate and does not need to call the TTS API.

**Evidence**

- Tests: `UV_CACHE_DIR=/tmp/commute-podcast-uv-cache make check`
- Recovery exercises: `docs/v03-recovery-exercises.md`
- Paid integration: skipped unless `RUN_REAL_API_TESTS=1` is set.

**Failure or surprise**

- Existing audio is now reused only after `ffprobe` validation; an invalid part is regenerated.

**Decision and tradeoff**

- Decision: Keep actual provider cost nullable until the `SpeechProvider` contract exposes usage.
- Benefit: The manifest does not present an unverified estimate as a bill.
- Cost: Actual billing is not yet visible locally.
- Revisit when: Provider comparison or cloud billing metadata is added.

**Next experiment**

- Add a second provider and compare quality, latency, cost, and failure behavior in Version 0.4.

---

## 2026-08-23 — v0.3 complete — first recovery-tested episodes

**What I built**

- Completed the local hardening stage and generated the first two episodes.

**What I can now explain**

- The local generator can recover completed chunks, reject invalid audio, and produce a validated
  final MP3 with observable phase transitions.

**Evidence**

- Completed the v0.3 recovery exercises.
- Generated and validated two real episodes in `episodes/`.

**Next experiment**

- Begin Version 0.4 by adding a second TTS provider and comparing it with OpenAI using the same
  evaluation script.

---

## 2026-08-23 — metadata — library-ready episodes

**What I built**

- Embedded ID3v2.3 title, artist, album, album artist, genre, comment, and year metadata during
  FFmpeg assembly.
- Added a regression test and retagged the first two final episodes.

**What I can now explain**

- Audio content and media metadata are separate concerns: TTS creates the sound, while FFmpeg
  packages the finished file for media-library software.

**Evidence**

- `ffprobe` shows metadata on both final MP3 files.

**Next experiment**

- Start Version 0.4 provider comparison with a shared evaluation script.

---

## 2026-08-24 — v0.4 kickoff — transcript source of truth

**What I built**

- Added the Version 0.4 task list, provider-evaluation walkthrough, blind listening scorecard, and
  repository-backed `content/episodes/` transcript format.

**What I can now explain**

- ChatGPT can remain a drafting interface while Git-backed Markdown remains the durable reviewed
  input for generation.
- Provider comparisons are only meaningful when every provider receives the same transcript and
  evaluation settings.

**Evidence**

- [Version 0.4 walkthrough](stage-02-provider-evaluation.md)
- [Evaluation scorecard](v04-evaluation-scorecard.md)
- [Transcript library format](../content/episodes/README.md)

**Next experiment**

- Add transcript validation and generate one episode from `content/episodes/` before adding the
  second provider adapter.

---

## 2026-09-04 — v0.4 — teaching-episode depth standard

**What I built**

- Defined a target of 18–22 minutes, approximately 2,700–3,300 spoken words, for new episodes.
- Added a rubric requiring mental models, mechanisms, stories or worked examples, failure modes,
  tradeoffs, and a practical recap without filler.

**What I can now explain**

- A news summary and a learning episode optimize for different outcomes: the latter needs enough
  narrative and technical detail to build a transferable mental model.
- Word count is a useful pre-generation proxy for depth, but editorial review must still judge
  whether the additional words teach rather than repeat.

**Evidence**

- [Editorial standard](../content/episodes/README.md)
- [ADR 0008](decisions/0008-teaching-episode-depth.md)

**Next experiment**

- Write and review the next transcript against the rubric before generating its audio.

## 2026-10-22: Early Apple Podcasts distribution slice

Implemented portable RSS generation without changing TTS orchestration. Deterministic tests
exercise stable GUIDs and dates, XML escaping, content-addressed media, and preservation of the
previous feed on invalid audio. Hosting and device playback remain unverified. Reproduce the
walkthrough in `docs/apple-podcasts.md` and explain why the catalog is durable local state and
why an unlisted feed URL is a bearer credential.

Verification: `make check` passed (24 tests passed, one paid integration test skipped). Built the
portable feed twice from 26 existing finished episodes using an explicitly nonfunctional
`example.invalid` rehearsal URL; all 26 passed ffprobe validation. Generated output and local
catalog remain ignored by Git. No speech API calls or hosting resources were used.

## 2026-10-23: Speech quota recovery

The preceding real batch generated 10 additional episodes before exhausting prepaid API credits.
Quota failures were retried and the batch continued through later scripts. Added structured billing
error classification, batch deferral, a single retry layer, and connection reuse. Preserve chunk
boundaries and completed artifacts during continuation. Tests exercise the actual SDK error shape
without paid calls. The character-based cost estimate remains a legacy heuristic, not API billing.

Verification: `make check` passed with 28 tests passed and one paid test skipped. The authorized
real continuation reused September 24 chunk 1, successfully generated chunk 2, and validated it
with ffprobe. The remaining batch continues in `episodes/batch-resume.*.log`; completion is pending.

## 2026-10-25: Automatic S3 publication

Added a Boto3 publisher and made the pending-generation shell script select `--publish`. The
publisher validates hashed local media, skips matching existing objects, and uploads RSS last.
Failed generation skips publication; failed publication can be retried without TTS. Tests use fake
S3 clients, including HEAD permission errors, transfer failures, and dry-run network exclusion.
README now covers AWS login, .env variables, bucket/CloudFront setup, publication, and subscribing.
Learn to explain the feed-last commit point and the distinction between local and hosted durability.

Verification: `make check` passed (44 tests passed, one paid integration test skipped), and the shell
script passed `bash -n`. A real local `publish --dry-run` rebuilt and verified 65 referenced MP3s
with the configured hosting settings and uploaded zero objects. No paid TTS or live AWS requests
were made during verification. Hosted playback and a real publication remain operator acceptance.

## 2026-10-25: Transcript access and chronological dates

Root cause: RSS publication dates used MP3 modification times, so regenerated/copied recordings
sorted by artifact activity rather than episode date. Corrected dated catalog records while
preserving GUIDs and media URLs. Narration text now becomes escaped HTML with standard transcript
tags and links in episode notes. Apple documents that native transcripts are unavailable for private
RSS feeds, so the readable linked page is the supported fallback.

`make check` passed (48 passed, one paid test skipped). Local and hosted feed checks confirm 65
episodes with descending dates and 64 transcript links. Published all 64 pages while skipping all
65 existing audio objects; no speech API calls. The first attempt exposed an AccessDenied on a new
top-level transcript path. Hosting under `media/transcripts/` uses the existing media-prefix grant
without expanding IAM permissions. CloudFront returned HTTP 200 with text/html for a transcript.
One imported `engineering-commute-2026-08-25-hyperpod.mp3` has no saved script; its transcript
remains unavailable pending verified source text or an explicitly authorized transcription workflow.
Device-native transcript UI remains unsupported by Apple for private feeds; iPhone refresh and the
listener's preferred episode sort remain device acceptance steps.

## 2026-12-15 — Scheduled series publisher

Implemented immutable existing-audio import, private S3 release descriptors, stable derived GUIDs,
default read-only checks, previous-feed backups, conditional writes and a gated morning workflow.
Offline tests prove repeat publication needs no local catalog/audio or speech provider. They also
exercise future releases, conflicting imports, missing media/state, and concurrent feed changes.
Hosted playback, OIDC access and reviewed live activation remain pending; unit tests do not prove
those properties. Reproduce the isolated acceptance exercise in `docs/daily-series-publishing.md`
and explain why runner caches cannot be the durable source of identity or paid audio.

Validation evidence: `make check` passed with 64 tests passed and one opt-in paid integration test
skipped. An offline import/publication smoke check used an existing 823.536-second paid MP3 with
in-memory S3, rendered one entry, then retried from durable state with `updated=false`. Restoring
those exact audio bytes passed `ffprobe` as MP3. No speech request, AWS write, hosted validation,
or live RSS update was performed. `git check-ignore` confirmed both interview QA transcript files
and the interview-practice script remain excluded.

Environment follow-up: discovered the existing `podcast-production` environment with `main`-only
branch policy, a required reviewer, secrets `AWS_ROLE_ARN`, `PODCAST_BASE_URL`, `PODCAST_S3_URI`,
and variable `AWS_REGION`. Bound the publisher to that environment instead of assuming repository
secrets. Corrected the OIDC trust template to the environment subject. The private-state secret is
still absent. AWS policy/trust inspection through the local session could not complete because
login refresh is required; no AWS policy changes or live publication were attempted. Required
reviewers remain in place, so scheduled jobs cannot yet run unattended.

## 2026-12-16 — Diagnose the first authenticated publisher check

Run 49729546409 successfully assumed the AWS role but failed in the read-only connection/media
check. No publish step ran. The initial redaction policy hid all exception details, preventing an
exact diagnosis. Added allowlisted operation/error-code diagnostics and tests that reject private
SDK messages and unknown fields. Rerunning the check is still needed to identify the S3 failure;
permissions are a hypothesis, not a confirmed root cause.

## Personal worker container slice

The existing CLI now runs in a non-root Python/ffmpeg image with explicit runtime configuration and writable scratch. The image has an allowlisted build context and no installed private content. Offline smoke checks prove CLI dry runs, actual synthetic audio assembly/normalization/validation, read-only inputs, runtime identity and the existing paid-render opt-in guard.

Reproduce `make container-build`, `make container-smoke` and the engine's normal `make check`. Explain which files are image inputs, installation inputs, scratch and durable S3 state, and why CI builds software while production job execution can later live in AWS. Record the actual image digest and platform before deploying it; neither this image nor its dry run enforces the future job/daily budget by itself.


## Personal worker Terraform — plan preparation, December 21, 2026

Prepared a standalone Fargate Terraform root and a read-only installation inventory. Existing hosting is in us-west-2; no existing ECS/ECR installation was found. The saved foundation plan adds 15 resources, changes none and destroys none. Its task role only lists/reads the literal private-state prefix. A null image digest creates no task definition; the second reviewed pass will register the tested release after registry upload.

Offline Terraform tests exercise task defaults, non-root/read-only execution, image pinning, invalid scopes/digests, foundation-only behavior, real local IAM document scope/trust and optional state KMS access. Docker smoke checks also verify the declared volume is writable by UID10001 with a read-only root. CI validates Terraform without cloud credentials. Resource creation, IAM apply authorization, actual image pull, Fargate volume behavior, task exit/logs and post-apply drift remain unverified until the reviewed deployment.

Learning exercise: explain provider/resource/data/state/output; distinguish role identities; trace a dependency from VPC to task launch; explain why network addressability and inbound authorization differ; predict the two plans' resource counts; explain why deployment is not atomic and why state must survive a partial failure. Current price assumptions and teardown steps are in the Terraform walkthrough. No speech spending or production cutover is part of this slice.


## Hosting adoption preparation — December 23, 2026

The owner requested hosting ownership before deployment. Extended one root, now `infra/personal`, rather than adding modules or services. Read live S3/CloudFront configuration and prepared eight optional native imports: bucket, five bucket configuration/policy resources, distribution and OAC. The existing WAF association is kept by reference. Existing settings/tags and distribution-scoped delivery access are preserved privately; fresh defaults do not silently harden an import. Added offline tests for defaults, preservation overrides, policy boundaries, nested-prefix rejection and incomplete adoption IDs. Test provider endpoints are local-only, so unexpected import reads cannot contact AWS.

Learning: import maps identities but can still propose changes. A legacy empty origin block and policy-version difference produced unwanted update proposals; remove/match them before accepting the plan. Final live plan verified: 8 imports, 15 additions, zero updates/deletions; every hosting import is a no-op, the policy is structurally identical and the distribution identity/domain are unchanged. Read-only delivery checks passed: same 72-item feed/hash, HTTP200 feed, HTTP206 audio range and HTTP403 existing private canary. Hosted CI and deployment remain separate recorded gates. Earlier worker-only saved plan is superseded. No AWS write, media copy, feed rewrite, cache invalidation, narration or publisher cutover is authorized by this preparation.


## Applied personal installation and isolated AWS worker — December 26, 2026

The owner explicitly authorized the reviewed plan, image upload, task registration and isolated test. Apply succeeded with eight hosting imports, 15 worker additions and zero updates/deletions. State is now real and must be retained privately; local backups were created on the FileVault-enabled volume. Existing hosting was not rebuilt. Built/smoked the reviewed application image, pushed it to private ECR, pulled by registry digest and verified Linux ARM64/config identity before registering one task definition.

The AWS API returns explicit empty container fields. Their omission initially produced a spurious task-definition replacement plan. Declaring empty capability additions, port mappings, system controls, inherited volumes and configure_at_launch=false matched existing state; a fresh plan converged without another registration. This is a live round-trip regression check, not a fixture that merely repeats the source configuration.

One Fargate task passed scratch access, private-prefix list/read and outside-list denial, exited0 and stopped. No speech request or publication occurred; zero active tasks remained. A host-side log-read timeout was recovered via another read API using the saved task identity/client token; no duplicate job was launched. Post-run Terraform has zero changes. CloudFront config, S3 policy/settings and the 72-item feed/hash were unchanged; feed200, range206 and existing private canary403 remained valid.

Learning checkpoint: `.tf` is HCL configuration, interpreted by the Terraform CLI and provider. The CLI must run somewhere (local, runner or managed execution), but it is neither an always-running AWS component nor part of the podcast image. State maps local resource addresses to real identities. A successful RunTask submission is weaker evidence than exit0 plus logs, stopped status and no active tasks. Control-plane log retrieval failure is not a reason to submit a duplicate task. Step2 is complete; the next gate is private inputs/job identity, not unattended paid generation or a publisher cutover.


## Approved-input connection — implementation

Added a pure approved-input contract with exact Git/blob checks, stable source/profile/config/release identity and bounded private-S3 loading. The existing intake receipt is reused rather than creating another editorial database. The worker remains read-only, and the new CLI planning path never invokes speech/publication. Offline tests cover stable duplicate submissions, source/receipt/profile tampering, release mismatch, unapproved/dirty files and namespace escape. Actual real-original cloud acceptance remains pending.

## Step 4: durable spending admission (local)

Implemented an S3 conditional-write allowance ledger and operator policy in the intake renderer.
Recovery tests demonstrate that saved audio is reused and uncertain outcomes stop for manual
reconciliation. Request/character caps are hard admission bounds; dollar allocations are estimates.
No live worker permission or narration activation changed. The container rebuild remains blocked
on Docker frontend resolution; the cached runtime timeout binary passed TERM/KILL checks.

Learning target: explain reservation-before-dispatch, pause versus in-flight requests, and why
timeout is not evidence that retrying is free. See [the walkthrough](speech-safety.md).

## Public GHCR acceptance

Published a native ARM64 image after source and offline container checks. Anonymous download and
a second local smoke check passed. AWS pulled the pinned public digest without a registry secret,
passed read-only deployment acceptance and stopped. ECR IAM grants were removed; old ECR images
were retained through a non-destructive Terraform ownership removal. Narration stays disabled.

Learning target: distinguish the registry from the runtime and explain how each installer can
run private jobs without giving a shared GitHub runner access to their AWS account.

## Step 4: guarded cloud rendering

Added approved-job rendering with a read-only default, a separate explicit paid flag, private-only
finished audio/transcript and existing durable admission/recovery. Optional Terraform write scopes
exclude policy, input and publication objects and require conditional headers. Owner initialization
creates disabled controls once and never repairs a missing ledger by resetting it.

Learning target: explain why input approval, paid request, spending policy and runtime permissions
are separate gates. Paused AWS acceptance passed with expected exit2, unchanged controls/artifacts, zero reservations and no active tasks. All 149 source tests and 15 Terraform tests passed; IAM simulation passed11 prepared-policy cases. The write grant remains unapplied and no paid sample is authorized.

## Configurable speech and Polly proposal

Added a small explicit provider registry and Polly standard/neural backend while retaining the
existing SpeechProvider boundary and durable checkpoints. Unsupported voice prompts fail instead
of being ignored. Adapter input limits apply to planning and rendering; full-plan capacity is
checked before new requests. SDK retries stay disabled.

Compared published usage rates and chose Neural as the initial AWS-native listening-test proposal;
Standard remains cheaper in the same backend. Runtime synthesis permission is prepared but off,
and live configuration and paid calls remain unchanged. Explain registry selection versus runtime
permission, character pricing versus token pricing, and advisory full-plan checks versus per-call CAS.

## Saved-audio isolated publishing acceptance

Imported the approved full Polly recording using existing stage/publish functions. A scoped
operator client limited operations to new test delivery/private catalog prefixes. RSS/transcript
HTTPS 200 and MP3 range 206 passed; repeated publish was unchanged with stable GUID. Production
72-item RSS bytes/ETag and speech controls stayed identical. No speech provider was constructed.
This proves saved-audio delivery, not a deployed AWS publishing command or production cutover.
Explain why a publisher can recover without narration, why RSS is written last, and why distinct
execution permissions and publishing authority matter. Device acceptance is the next check.

## AWS saved-audio publication implementation

The publisher accepts only a hash-addressed private manifest and a deployment-selected acceptance
destination. It verifies saved recording/transcript bytes before invoking existing stage/publish
functions, with no speech dependency. Terraform keeps publication independent of disabled
render/Polly flags. A first feed is discovered using a prefix-scoped list, preserving narrow IAM.
Tests cover safe rejection and restart after RSS failure; cloud acceptance follows image review.

## AWS saved-audio publication acceptance

Three separate finite Fargate tasks passed validation, isolated write and fresh-task no-op retry.
The test show label changed, while URL/GUID/media stayed stable. Production RSS bytes/ETag and
paused speech policy/ledger stayed identical. No narration occurred; temporary test writes were
removed and a final no-drift plan passed. This proves manual cloud publishing, not production
authority cutover or unattended scheduling. The owner already accepted test-feed device playback.

## Read-only production handoff planning

The live feed has 72 unique GUIDs; six due canonical descriptors already match its managed series.
Day 001 already has its production GUID and a different recording from the Polly acceptance audio.
Rendering/merging the real catalog previews a no-op that retains all existing item XML and show
metadata. Read-only media checks passed; feed/controls stayed unchanged. A review-only handoff
plan fences the old writer before authorizing AWS and reverses that ordering for rollback. No
workflow/permission change, task launch, narration or production write was performed.

Explain why ECS is orchestration and Fargate is compute, why role authority differs from feed
content, and why test series identity must never be substituted for production identity.
