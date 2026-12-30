# Architectural decision records

ADRs preserve important context for future Codex chats and portfolio reviewers. Create an ADR when
a choice materially constrains architecture, operations, security, cost, or future implementation.
Do not create one for trivial formatting or easily reversible local refactors.

## Status values

- `Proposed`: under active evaluation
- `Accepted`: current direction
- `Superseded`: replaced by a newer ADR
- `Deprecated`: intentionally retained only for compatibility

## Index

| ADR | Decision | Status |
| --- | --- | --- |
| [0001](0001-local-first-vertical-slice.md) | Build a complete local vertical slice before cloud infrastructure | Accepted |
| [0002](0002-provider-protocol.md) | Isolate TTS vendors behind a structural protocol | Accepted |
| [0003](0003-resumable-chunk-artifacts.md) | Preserve numbered chunk artifacts for recovery and inspection | Accepted |
| [0004](0004-ffmpeg-audio-processing.md) | Use ffmpeg for assembly and loudness normalization | Accepted |
| [0005](0005-explicit-episode-job-state.md) | Represent episode progress with explicit job state | Accepted |
| [0006](0006-embed-episode-metadata.md) | Embed episode metadata in generated MP3s | Accepted |
| [0007](0007-repository-transcript-source-of-truth.md) | Keep reviewed transcripts in the repository | Accepted |
| [0008](0008-teaching-episode-depth.md) | Target 18–22 minute learning episodes | Accepted |
| [0009](0009-batch-generation-and-finished-directory.md) | Batch generation skips published transcripts | Accepted |
| [0010](0010-private-podcast-feed.md) | Publish a portable private podcast feed before cloud orchestration | Accepted |
| [0011](0011-quota-aware-speech-retries.md) | Stop on exhausted speech credits and use one retry layer | Accepted |
| [0012](0012-publish-with-boto3-after-generation.md) | Publish through Boto3 after a successful generation batch | Accepted |
| [0013](0013-episode-dates-and-script-transcripts.md) | Correct episode dates and publish readable narration scripts | Accepted |
| [0014](0014-durable-scheduled-series-publisher.md) | Publish a durable series catalog without generating speech | Accepted |
| [0018](0018-personal-worker-container.md) | Package the personal worker as a finite CLI container | Accepted |
| [0019](0019-minimal-personal-fargate-terraform.md) | Deploy a standalone personal worker with Terraform | Partially superseded |
| [0020](0020-adopt-hosting-in-one-personal-root.md) | Adopt hosting and worker in one personal Terraform root | Partially superseded |
| [0021](0021-private-inputs-through-s3.md) | Connect approved private inputs through existing S3 | Accepted |
| [0022](0022-durable-speech-admission.md) | Durable speech admission without another service | Accepted |
| [0023](0023-public-ghcr-worker.md) | Publish reusable worker code through public GHCR | Accepted |
| [0024](0024-guarded-private-cloud-render.md) | Default cloud rendering to read-only preflight | Accepted |
| [0025](0025-configured-speech-adapters-and-polly.md) | Select speech adapters through configuration; prepare Polly | Accepted |
| [0026](0026-isolated-publish-before-cutover.md) | separate saved-audio publication acceptance from production cutover | Accepted |

| [0027](0027-bounded-cloud-publish-only.md) | Bounded cloud publication using saved audio | Accepted |

| [0028](0028-proposed-single-writer-handoff.md) | Single-writer production handoff preserving identities | Proposed |

## Template

```markdown
# ADR NNNN: Decision title

- Status: Proposed
- Date: YYYY-MM-DD
- Stage: vX.Y

## Context

What problem or constraint requires a durable choice?

## Decision

What will we do?

## Consequences

What becomes easier, harder, more expensive, or constrained?

## Revisit when

What measurable condition would justify reconsideration?
```
