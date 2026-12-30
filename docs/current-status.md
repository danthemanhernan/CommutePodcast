# Current installation and next step

This is the current operational snapshot. Dated learning-log entries and ADRs preserve history;
they do not override this page. This installation uses reviewed development-branch code; pending
PRs have not been merged automatically. Other installations must review their own plans and permissions.

## What is working

1. Private Git profiles/topics and approved originals are pinned to a content commit. The operator
   creates immutable S3 input snapshots and a versioned job bound to the source, configuration,
   engine revision and image digest. The worker has no GitHub token or repository checkout.
2. GitHub Actions checks the public engine and publishes a code-only ARM64 image to public GHCR.
   ECS/Fargate pulls a pinned digest anonymously and runs one finite Python/ffmpeg process.
3. The shared `SpeechProvider` interface selects Polly or the legacy OpenAI adapter. Polly Neural /
   Matthew passed owner listening approval on a short sample and the full original episode.
   The agent/Dot adapter is still planned; no dedicated agent service is deployed.
4. The full recording is saved privately with its chunks, claims and transcript. Its six speech
   requests reserved $0.30 of the approved $0.45 allowance; estimated synthesis was $0.229568.
   The 13m47s duration reflects the approved text; it was not padded. Actual billing is unverified.
5. Saved-audio publishing first passed locally, and the owner confirmed the test feed in Apple
   Podcasts. The cloud `publish-job` command then passed read-only byte/MP3 validation and clean-task
   reuse of that existing test feed without any RSS rewrite. A fresh isolated AWS destination
   additionally passed first publication (`updated=true`) and clean-task retry (`updated=false`).
   Both existing production and device-tested feeds stayed unchanged. HTTPS RSS/transcript
   returned 200 and audio seeking returned 206. Existing show metadata is deliberately retained;
   the fresh feed uses the new “AWS acceptance” label.
6. The existing 72-item production feed retained identical bytes and ETag. Speech policy and
   ledger retained identical bytes and ETag. No new narration occurred. All tasks stopped with
   exit 0, no active tasks remained, and the temporary test publishing grant was removed.
   Production writer cutover and unattended scheduling remain pending.

## Current safety state

Speech policy is paused. `enable_polly_speech`, `enable_render_writes` and
`enable_isolated_publish_writes` are false; no provider
secret is selected. The application role has only private-prefix S3 List/Get. Existing durable
claims and reservations remain intact. Publication did not change the policy or ledger. The
publisher is a separate command/task using the same image as the guarded renderer. Narration
alone cannot write RSS/delivery files. Publishing does not construct a speech provider.
No schedule, queue, database, API server, NAT gateway or always-running ECS service is deployed.

The existing GitHub publisher remains the production authority. The cloud publisher uses
separate acceptance destinations configured by Terraform. Its temporary
IAM scope allowed only conditional test media/catalog/RSS writes and was removed after acceptance.
It changes no existing production secret and grants no production-delivery write access.

## Components and permissions

| Component | Runs where / responsibility | Access |
|---|---|---|
| Public engine + public template | GitHub; reusable code and fictional starter | CI reads source; image workflow has temporary packages:write |
| Private editorial repository | GitHub; profiles, topics, approved scripts and engine pin | Owner/content CI; no private content baked into image |
| Operator + Terraform CLI | Trusted computer; review/apply infrastructure and submit jobs | Current operator authority is broad; workers do not inherit it |
| Public GHCR | Container registry outside the AWS boundary | Anonymous digest-pinned pulls; GitHub CI publishes |
| ECS/Fargate | ARM64, 0.5 vCPU / 1 GiB, non-root, read-only root, writable /work | No ingress; HTTPS egress through temporary public IPv4; finite task |
| Execution role | ECS bootstrap | Scoped CloudWatch stream/event writes; no ECR or selected secret grants |
| Application task role | Python process | Private S3 List/Get now; temporary narration/Polly or acceptance-publication scopes only after approval; all off now |
| S3 private prefix | Same bucket; originals, jobs, policy, ledger, claims, chunks and catalog | Not readable through CloudFront; worker cannot edit owner policy |
| S3 delivery prefix | RSS, hashed MP3s and transcript HTML | Existing publisher writes; CloudFront OAC reads only delivery |
| CloudFront + existing WAF | HTTPS RSS/media and range playback | Distribution-bound OAC; WAF association retained, rules outside Terraform |
| Existing GitHub publisher | Production feed writer, OIDC role + reviewed environment | Scoped S3 List/Get/Put and multipart abort; no DeleteObject |
| Podcast app | Reads RSS and audio | Possession of URL; no listener account authentication |

Terraform manages 23 objects: eight adopted hosting objects, fourteen worker-foundation objects
and one task definition. Old ECR images remain outside Terraform ownership for rollback. State is
private/local with protected backups; shared/CI apply requires a reviewed locked remote backend.
Terraform is an executable CLI that interprets HCL `.tf` files and tracks real resource identities
in state. It must run somewhere to plan/apply, but need not be installed inside the podcast worker.

## Release and next gate

Deployed image: `sha-1cecfac2eab588516a73560a274a6e4370b6ebc3`,
source `1cecfac2eab588516a73560a274a6e4370b6ebc3`,
public GHCR digest `sha256:78bc1fc3ce6de0b5bee39c551982e87541c16479fd380c5560e910c1c9b80a1c`.
The original private narration job/receipt retains its rc.3 engine identity; the publication
manifest binds the saved recording to this new publishing release. The private editorial engine pin is
now upgraded to this tested release for future jobs. Historical approved inputs, rendering manifests,
receipts, chunks and recording provenance remain unchanged.
Documentation edits do not rebuild or replace that image.

The [single-writer cutover plan](production-cutover-plan.md) is prepared for review only.
Read-only inspection confirmed six due canonical records, including the already-published Day 001;
the existing publisher previews a 72-item no-op. No authority, permissions or feed were changed.
Next: review that plan before implementing or deploying the production guard. The isolated AWS publish-only path
is proven, but this command deliberately rejects production destinations. Do not switch writers,
change existing subscriptions, enable narration or add a scheduler as part of acceptance. Subsequent
scheduling needs an agreed timezone, deadline, failure notification and pause/recovery exercise.
Keep editorial approval, deployment approval, IAM access, spending allowance and production
publication as distinct gates.

[Linear plan](personal-installation-plan.md) · [Terraform](terraform-worker.md) ·
[Publication test](isolated-publication.md) · [AWS publishing](cloud-publication.md) · [Speech adapters](speech-adapters.md)
