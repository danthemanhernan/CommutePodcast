# Commute Podcast learning roadmap

> Current personal installation: [status](docs/current-status.md).
> Older version maps and dated entries below are historical; queues/databases/MCP remain deferred.
> Steps 1–4 and isolated saved-audio publication passed. Production cutover/scheduling remain pending.


This roadmap turns the project into a staged engineering capstone. Each version delivers a usable
vertical slice, teaches a defined set of skills, records important decisions, and has objective
exit criteria. Checkboxes describe repository state, not aspirations.

## Active personal-installation sequence

The current scope is one owner and a few jobs per day. Follow [the linear plan](docs/personal-installation-plan.md); it supersedes the older version map's assumption that another speech vendor, queue, database or hosted agent API must come next.

- [x] Existing-audio delivery and Apple Podcasts acceptance for the current installation.
- [x] Package a non-root finite worker image and pass local offline runtime/CLI/synthetic-audio checks.
- [x] Add container build/smoke verification to CI (see PR checks for runner results).
- [x] Prepare unified hosting/worker Terraform, offline tests and a private 8-import/15-add/0-change/0-destroy adoption plan.
- [x] Apply the approved unified plan; verify unchanged hosting, no drift and one successful isolated Fargate task with zero active tasks afterward.
- [x] Bind approved private inputs and profile/config/source/engine identity to each job; verify the real-original AWS planning gate.
- [ ] Prove bounded narration and durable recovery with a separately approved paid sample.
- [ ] Complete isolated end-to-end publication and a reviewed single-publisher cutover.
- [ ] Confirm timezone/deadline and verify scheduling, alerts, pause and recovery.
- [ ] Connect the agent/editorial adapter to the same job interface.
- [ ] Reproduce the installation, upgrade and recovery from a clean template/clone.

See [ADR 0018](docs/decisions/0018-personal-worker-container.md). Packaging is verified. [Step 2](docs/terraform-worker.md) now prepares the worker Terraform plan; deployment and isolated AWS execution remain pending approval/acceptance. See also [ADR 0019](docs/decisions/0019-minimal-personal-fargate-terraform.md).

## How to use this roadmap

For every version:

1. Read the learning objectives before changing code.
2. Complete the smallest runnable vertical slice.
3. Run the verification checklist and preserve evidence.
4. Explain the design in your own words in `docs/learning-log.md`.
5. Record decisions that constrain later stages under `docs/decisions/`.
6. Mark the version complete only when its exit criteria pass.

## Version map

| Version | Stage | Deliverable | Primary learning | Status |
| --- | --- | --- | --- | --- |
| `v0.1` | 1A | Script planning and configuration | Python packaging, CLI design, configuration | Complete |
| `v0.2` | 1B | Local TTS-to-MP3 pipeline | APIs, dependency inversion, file workflows | Complete |
| `v0.3` | 1C | Production-ready local generator | resilience, observability, audio QA | Complete |
| `v0.4` | 2A | Second provider and comparison harness | adapter pattern, evaluation design | Next |
| `v0.5` | 2B | Containerized asynchronous worker | Docker, jobs, idempotency | Planned |
| `v0.6` | 3A | AWS queue-to-object-storage slice | SQS, ECS, S3, IAM, Terraform | Planned |
| `v0.7` | 3B | Cloud status and metadata service | DynamoDB, APIs, observability | Planned |
| `v0.8` | 4 | Remote MCP server and private plugin | MCP tools, schemas, auth, async UX | Planned |
| `v0.9` | 5 | Scheduled research-to-audio workflow | orchestration, evaluation, scheduling | Planned |
| `v1.0` | 6 | Private podcast feed | RSS, distribution, operations, portfolio polish | Planned |

---

## Stage 1 — local generation

### Version 0.1: plan a podcast locally

**User outcome:** inspect a script and understand how it will be generated without spending money.

**Learning objectives**

- Explain how `pyproject.toml` creates an installable Python package and CLI entry point.
- Explain the difference between source code, configuration, generated artifacts, and secrets.
- Use immutable dataclasses to turn raw TOML into typed application configuration.
- Design a CLI command that delegates work instead of containing business logic.
- Write deterministic tests around text-processing boundaries.

**Feature checklist**

- [x] Python 3.12 package managed with `uv`
- [x] `commute-podcast` console entry point
- [x] TOML configuration for show, voice, chunking, output, and loudness
- [x] `plan` command with word, character, duration, chunk, model, and voice summary
- [x] Paragraph-, sentence-, and word-aware chunking
- [x] Unit tests for valid and invalid chunk boundaries
- [x] Example technical podcast script

**Practice checklist**

- [x] Change the target chunk size and predict the result before running `make plan`.
- [x] Add a paragraph that exceeds the maximum and inspect how it is split.
- [x] Explain why a target and a hard maximum are separate settings.
- [x] Trace the `plan` command from shell entry point to JSON output without running it.

**Exit criteria**

- [x] `make plan` succeeds without an API key.
- [x] No returned chunk exceeds `max_chunk_characters`.
- [x] Tests prove paragraph order is preserved.

### Version 0.2: generate a local MP3

**User outcome:** convert a Markdown script into a normalized, playable MP3.

**Learning objectives**

- Explain dependency inversion using `SpeechProvider` and `OpenAITTSProvider`.
- Safely authenticate an SDK with an environment variable.
- Break an expensive workflow into resumable intermediate artifacts.
- Use a subprocess safely to assemble and normalize audio with `ffmpeg`.
- Distinguish a dry run, unit test, integration test, and real production operation.

**Feature checklist**

- [x] Provider protocol independent of OpenAI
- [x] OpenAI `gpt-4o-mini-tts` streaming adapter
- [x] Configurable model, voice, format, and delivery instructions
- [x] Per-chunk text and audio artifacts
- [x] Resume behavior that skips existing audio parts
- [x] MP3 concatenation at 160 kbps
- [x] Optional EBU R128 loudness normalization targeting -16 LUFS
- [x] Episode manifest with reproducibility metadata
- [x] Dry-run path that avoids an API call
- [x] Local ChatGPT Work skill

**Practice checklist**

- [x] Generate and listen to the pilot episode.
- [x] Inspect the manifest and map every field to its source in code.
- [x] Interrupt a multi-chunk generation and verify completed parts are reused.
- [x] Compare normalized and non-normalized output with `ffprobe`.
- [ ] Explain why the provider object is created in the CLI but used by the orchestrator.

**Exit criteria**

- [x] The user successfully generated and played an episode.
- [x] `make check` passes locally.
- [ ] A two-chunk real generation resumes correctly after interruption.
- [ ] `ffprobe` confirms the finished MP3 is valid and the loudness target is reasonable.

### Version 0.3: harden the local vertical slice

**User outcome:** trust the local pipeline for repeated 5–15 minute episodes.

**Learning objectives**

- Design explicit job state rather than inferring all state from file existence.
- Implement bounded retries, backoff, and failure classification.
- Add structured logs and correlation IDs suitable for later cloud aggregation.
- Measure duration, latency, characters, cost estimates, and provider failures.
- Build integration tests without making the normal test suite depend on a paid API.

**Implementation checklist**

- [x] Define an `EpisodeJob` model and explicit statuses.
- [x] Separate planning, synthesis, assembly, and publication steps.
- [x] Add structured JSON logging with episode and chunk identifiers.
- [x] Add bounded retry/backoff for transient provider failures.
- [x] Write atomically to temporary audio files before marking chunks complete.
- [x] Add a `validate` command using `ffprobe`.
- [x] Add estimated and actual cost fields to the manifest.
- [x] Add configurable pronunciation replacements.
- [x] Add an opt-in real-API integration test.
- [x] Document failure injection and recovery exercises.

**Exit criteria**

- [ ] A forced mid-generation failure resumes without duplicate API calls for completed chunks.
- [ ] Invalid or partial audio is not mistaken for a completed chunk.
- [ ] Logs trace one episode across every processing step.
- [ ] A 15-minute episode passes automated validation.

**Completed slice evidence**

- `EpisodeJob` now records `planned`, `synthesizing`, `assembling`, `completed`, and `failed`
  states in the episode manifest.
- Unit tests cover the valid forward path and rejection of an invalid transition.
- The recovery exercise was completed and two real episodes were generated and validated.

---

## Stage 2 — provider evaluation and containerized jobs

### Version 0.4: compare TTS providers

**User outcome:** maintain a durable transcript library and select a TTS provider from evidence
rather than intuition.

**Learning objectives**

- Apply the adapter pattern to APIs with different request and response shapes.
- Create repeatable human listening evaluations.
- Separate objective metrics from subjective voice-quality judgments.
- Compare cost, latency, pronunciation, expressiveness, and operational complexity.
- Keep transcripts, source citations, and editorial status in the repository as the source of truth.

**Implementation checklist**

- [x] Add a batch CLI path that generates dated transcripts from the content library.
- [ ] Add transcript validation and a CLI path that generates from the content library.
- [ ] Preserve source URLs, editorial status, and transcript hashes in episode manifests.
- [ ] Apply the 18–22 minute teaching-episode editorial rubric with deep dives, examples, stories,
      tradeoffs, and non-repetitive recaps.
- [ ] Add ElevenLabs or another provider adapter without changing orchestration.
- [ ] Create a fixed evaluation script containing technical terms and transitions.
- [ ] Capture latency, cost, failures, and output metadata per provider.
- [ ] Create a blind listening scorecard.
- [ ] Record the selected default in an ADR.

**Exit criteria**

- [ ] One command generates comparable samples from two providers from the same transcript.
- [ ] A transcript can be reviewed, corrected, and regenerated without copying text through chat.
- [ ] A reviewed transcript in the target word-count range teaches its topic through mechanism,
      examples, failure modes, and tradeoffs rather than headline-level summary.
- [ ] Provider selection is documented with evidence and tradeoffs.

### Version 0.5: run generation as a containerized job

**User outcome:** submit work to a repeatable worker process independent of the laptop environment.

**Learning objectives**

- Build small, reproducible container images.
- Model work as immutable job input plus durable output.
- Understand idempotency, retries, health checks, and graceful shutdown.
- Keep secrets and generated data outside the container image.

**Implementation checklist**

- [ ] Add a multi-stage Dockerfile and non-root runtime user.
- [ ] Define a versioned job-request schema.
- [ ] Create one local queue-to-worker-to-output vertical slice.
- [ ] Mount scripts/output and inject credentials at runtime.
- [ ] Handle termination without corrupting job state.
- [ ] Add container build and smoke tests to CI.

**Exit criteria**

- [ ] A fresh machine can build the image and complete a dry-run job.
- [ ] Replaying the same job does not create conflicting episode state.

---

## Stage 3 — AWS production pipeline

### Version 0.6: SQS to ECS to S3

**User outcome:** submit a podcast job and receive a durable cloud-hosted MP3 without the Mac on.

**Learning objectives**

- Explain queue visibility timeouts, redrive policies, and dead-letter queues.
- Use IAM least privilege between producer, worker, and storage.
- Deploy an ECS Fargate task and understand its networking and lifecycle.
- Provision reproducible infrastructure with Terraform.
- Design S3 keys and metadata for idempotent job output.

**Implementation checklist**

- [ ] Provision SQS, DLQ, S3, ECR, ECS, logs, networking, and IAM with Terraform.
- [ ] Push the worker image through GitHub Actions.
- [ ] Consume one job, generate one episode, and upload one MP3 plus manifest.
- [ ] Configure timeouts and retries from measured local generation behavior.
- [ ] Add failure alarms and a cost budget.

**Exit criteria**

- [ ] The complete cloud slice works while the Mac is off.
- [ ] A poisoned message reaches the DLQ after the intended retry count.
- [ ] The worker can access only its required queue, objects, secret, and logs.

### Version 0.7: status, metadata, and observability

**User outcome:** query job status and retrieve a completed episode safely.

**Learning objectives**

- Model asynchronous state transitions in DynamoDB.
- Build APIs around eventual completion rather than long blocking requests.
- Use correlation IDs, metrics, dashboards, traces, and alarms.
- Generate time-limited download access instead of public buckets.

**Implementation checklist**

- [ ] Persist job state and conditional transitions in DynamoDB.
- [ ] Expose submit, status, list, and download-link operations.
- [ ] Add presigned S3 URLs with short expiration.
- [ ] Add CloudWatch metrics, dashboards, and alarms.
- [ ] Measure end-to-end latency and cost per episode.

**Exit criteria**

- [ ] Clients can distinguish queued, running, completed, and failed jobs.
- [ ] Episode objects remain private while approved users can play them.

---

## Stage 4 — ChatGPT MCP and plugin

### Version 0.8: remote MCP server

**User outcome:** ask ChatGPT Work to generate an episode and receive its status and playable link.

**Learning objectives**

- Design focused MCP tools with stable input/output schemas.
- Separate model-readable results from user-facing resources.
- Handle authentication, authorization, asynchronous jobs, and safe error messages.
- Evaluate direct and indirect tool selection from realistic prompts.

**Implementation checklist**

- [ ] Implement `generate_podcast`.
- [ ] Implement `get_podcast_status`.
- [ ] Implement `get_podcast_episode`.
- [ ] Implement `list_podcast_voices`.
- [ ] Deploy a secured HTTPS `/mcp` endpoint.
- [ ] Connect it as a private ChatGPT plugin.
- [ ] Add tool-selection and schema-contract evaluations.

**Exit criteria**

- [ ] ChatGPT invokes the correct tool from natural requests.
- [ ] Long jobs return quickly with a job ID and can be checked later.
- [ ] Unauthorized users cannot access episode metadata or audio.

---

## Stage 5 — autonomous research and publishing

### Version 0.9: scheduled research-to-audio workflow

**User outcome:** receive a useful personalized technical episode on a schedule.

**Learning objectives**

- Orchestrate research, synthesis, editorial QA, TTS, and publication as separate steps.
- Evaluate freshness, factual accuracy, topic diversity, and listener relevance.
- Design human approval boundaries and safe retry behavior.
- Prevent repeated stories and preserve source provenance.

**Implementation checklist**

- [ ] Define topic-selection preferences and exclusions.
- [ ] Collect current primary sources and retain citations.
- [ ] Generate a structured script with an editorial rubric.
- [ ] Add factual and pronunciation QA gates.
- [ ] Trigger the pipeline with EventBridge.
- [ ] Notify only when an episode is successfully published.

**Exit criteria**

- [ ] Five scheduled episodes complete without manual machine uptime.
- [ ] Every factual segment retains traceable sources.
- [ ] Repetition and relevance scores meet the documented rubric.

### Version 1.0: private podcast product

**User outcome:** episodes automatically appear in a private feed suitable for commuting.

**Learning objectives**

- Implement valid RSS podcast metadata and secure distribution.
- Operate deployment, rollback, retention, cost, security, and incident workflows.
- Present architecture, tradeoffs, measurements, and demos as a professional portfolio case study.

**Implementation checklist**

- [x] Build a private RSS feed from validated local MP3s with persistent IDs and dates.
- [ ] Host the feed over HTTPS and verify Apple Podcasts streaming, seeking, and refresh.
- [ ] Add episode retention and cleanup policies.
- [ ] Add authentication or unguessable subscriber access.
- [ ] Create operational runbooks and recovery tests.
- [ ] Add architecture diagrams, cost model, demo, and portfolio narrative.
- [ ] Tag `v1.0.0` after all acceptance criteria pass.

**Exit criteria**

- [ ] A podcast client automatically receives new episodes.
- [ ] Restore, rollback, and key-rotation exercises are documented and tested.
- [ ] The repository clearly demonstrates Python, API, data, cloud, IaC, CI/CD, MCP, security, and
  observability skills.

---

## Ongoing engineering checklist

Apply this to every pull request:

- [ ] The change maps to one roadmap objective.
- [ ] The smallest useful vertical slice works.
- [ ] Automated tests cover important behavior and failure paths.
- [ ] No secret or generated audio is committed.
- [ ] Documentation matches current behavior.
- [ ] A new durable architectural choice has an ADR.
- [ ] `make check` passes.
- [ ] The learning log contains evidence and a short reflection.

### Early distribution slice (2026-10-22)

Local `build-feed` and portable media packaging are implemented ahead of cloud orchestration.
See [the walkthrough](docs/apple-podcasts.md). Hosting and device acceptance remain pending;
v1.0 is not complete. Learners should reproduce a stable rebuild and explain GUIDs, immutable
media, feed-last publication, and bearer-link privacy.

### Quota recovery hardening (2026-10-23)

- [x] Distinguish exhausted billing credits from transient rate limits.
- [x] Stop batch generation on exhausted credits and report deferred scripts.
- [x] Eliminate nested SDK/application retries and reuse the speech client.
- [x] Test quota classification, early batch stop, and adapter client/request behavior.
- [ ] Complete the resumed real batch and validate finished MP3s after billing permits generation.

Learners should reproduce safe resumption and explain the difference between generated audio token
cost, connection overhead, and repeated failed requests. See ADR 0011 and the Stage 1 walkthrough.

### Automatic S3 publication slice (2026-10-25)

- [x] Generate pending episodes and publish through the shell entry point.
- [x] Keep Boto3 and hosting configuration outside audio generation orchestration.
- [x] Skip existing immutable media and publish RSS last; preserve local artifacts on upload failure.
- [x] Add publish-only retries and AWS-free dry runs; support AWS login profiles through CRT.
- [x] Test upload order, skip behavior, permission failures, corrupt media, dry runs, and CLI wiring.
- [ ] Verify a real upload and subsequent Apple Podcasts streaming/refresh on configured hosting.

Learners should reproduce a publish-only retry and explain why the RSS upload is the commit point,
why a HEAD permission failure is not a missing object, and how Boto3 finds AWS login credentials.

### Transcript access and episode chronology (2026-10-25)

- [x] Correct dated publication timestamps without changing episode GUIDs or audio URLs.
- [x] Export available narration scripts as readable HTML with RSS tags and episode-notes links.
- [x] Publish validated transcript assets before the feed and test transcript-upload failures.
- [x] Document the private-feed native transcript limitation, IAM access, and client sort settings.
- [ ] Verify updated transcript links and episode dates on the live feed and iPhone.

Learners should explain artifact timestamps versus editorial dates, stable identity during metadata
migration, and why an RSS feature cannot bypass a podcast client's platform limitations.

### Scheduled new-series publication slice (2026-12-15)

- [x] Create a dedicated `content/new-series/` release list and script home.
- [x] Stage existing paid recordings and transcripts into immutable media and private descriptors.
- [x] Reconstruct a retained series feed on clean runners with stable episode GUIDs.
- [x] Add a default read-only connection check, conditional feed writes and private RSS backups.
- [x] Add a main-only 6 a.m. Pacific workflow, gated by `PODCAST_DAILY_ENABLED`.
- [x] Test retries, future releases, catalog loss, media failure, and concurrent updates offline.
- [ ] Register the actual existing Day 001 recording and its release date.
- [ ] Configure private state storage, OIDC role, and GitHub Actions secrets.
- [ ] Pass isolated hosted playback/RSS acceptance twice with existing recordings.
- [ ] Complete one reviewed live publish, then enable the daily schedule.

This is a publisher of finished recordings, not autonomous research or speech generation. It does
not complete v0.9 or v1.0. See [the runnable walkthrough](docs/daily-series-publishing.md) and
[ADR 0014](docs/decisions/0014-durable-scheduled-series-publisher.md). The learner should reproduce
safe import/retry from clean runners and explain stable identity, immutable media, OIDC session
permissions, and compare-and-swap publication before activation.

Existing setup verified: `podcast-production` has feed/role secrets, region, a main-only branch
policy and a required reviewer. The workflow now uses that environment and its existing secret
names. Private-state configuration, actual AWS role assumption and unattended activation remain
unverified; the local AWS session requires login refresh. Preserve reviewer protection through
reviewed live acceptance before considering unattended runs.

Publisher connection evidence (2026-12-16): GitHub successfully assumed the production role with
the read-only session policy. The following S3/feed check failed; the original generic message
hid the cause. Safe diagnostics now distinguish allowlisted S3 operations/error codes and parsing
or configuration failures. Exact S3 cause and successful read-only acceptance remain pending a
rerun. Learners should distinguish role trust from resource authorization using that evidence.
# Personal installation: Step 4 checkpoint

- [x] Local durable request/character/allocation limits, pause and expiry checks.
- [x] Offline recovery tests for uncertain calls, saved audio and publication retries.
- [x] Default offline test isolation and explicit paid-test opt-in.
- [x] Rebuilt container smoke acceptance locally and on the hosted ARM64 runner.
- [x] Connect guarded cloud render-job with read-only default and private-only output.
- [x] Prepare conditional private artifact/ledger write permissions and disabled controls.
- [x] Verify paused cloud preflight on real approved inputs without paid narration.
- [ ] Review scoped write permissions, explicit budget and a short paid sample before activation.

The deployed worker remains read-only. See [the walkthrough](docs/speech-safety.md).


## Public reusable worker image

- [x] Prepare GHCR publishing after offline source/container checks; ARM64 matches the current task.
- [x] Prepare Terraform digest pinning without ECR pull grants or new ECR repositories.
- [x] Publish and verify anonymous digest pull; apply the verified migration and pass read-only AWS acceptance.

See [the image walkthrough](docs/public-worker-image.md).

## Speech adapter replacement proposal

- [x] Keep provider selection outside orchestration; add an explicit Polly adapter.
- [x] Share provider input limits and reject full plans that exceed allowance before new speech.
- [x] Prepare off-by-default regional synthesis IAM access without a provider key.
- [ ] Approve and test a private short listening sample; no paid request authorized yet.
- [ ] Review any full-episode budget/activation independently after sample acceptance.

See [speech adapters](docs/speech-adapters.md). Existing production config and runtime remain unchanged.

## Current manual acceptance checkpoint

- [x] Deploy public GHCR rc.3 and verify approved private job identity.
- [x] Pass Polly Neural sample and full-episode listening; pause policy/remove temporary grants.
- [x] Publish saved audio to an isolated feed; repeat is a no-op, HTTPS/ranges/transcript pass.
- [x] Preserve production RSS bytes/ETag and speech ledger/policy.
- [x] Confirm isolated-feed playback on the owner's device.
- [x] Add/review minimal AWS publish-only integration and isolated preflight/write/clean-task retry.
- [ ] Review single-writer production cutover.
- [ ] Review scheduling/timezone/notification and prove unattended recovery.

## AWS saved-audio publication implementation

- [x] Add a cloud-allowlisted publish-only job with immutable manifest and verified saved bytes.
- [x] Default to validation; require explicit write and acceptance-only destination configuration.
- [x] Scope Terraform publication grants independently from narration and production access.
- [x] Cover missing/tampered recordings, unsafe destinations, fresh-task retries and RSS failure.
- [x] Deploy the reviewed image and pass isolated cloud preflight/write/retry; close temporary grants.

See [the AWS publishing walkthrough](docs/cloud-publication.md).

## Production handoff planning — no activation

- [x] Explain ECS/Fargate responsibility and the selected intermittent-job cost tradeoff.
- [x] Inspect the real production catalog/feed read-only and preserve its 72 identities.
- [x] Confirm Day 001 is already published and prevent accidental test/alternate-recording promotion.
- [x] Prepare a no-op candidate, narrow policy proposals, ordered retirement/activation gates and rollback.
- [ ] Owner review/approval before implementation/deployment or live writer changes.

See [the proposed cutover](docs/production-cutover-plan.md). Narration remains paused.
