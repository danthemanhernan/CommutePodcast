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
5. A separate operator-run publish-only acceptance imported that exact MP3 into a new test delivery
   directory and private catalog. HTTPS RSS/transcript returned 200; audio seeking returned 206.
   A repeat publish made no change and retained the GUID. No speech provider was constructed.
6. The existing 72-item production feed retained identical bytes and ETag. The isolated feed has
   one episode. The owner has approved the recording; listening to the new test feed on the device
   is the next human check. This is not a production writer cutover or unattended end-to-end run.

## Current safety state

Speech policy is paused. `enable_polly_speech` and `enable_render_writes` are false; no provider
secret is selected. The application role has only private-prefix S3 List/Get. Existing durable
claims and reservations remain intact. Publication did not change the policy or ledger. The
publisher is separate from the guarded renderer: rendering alone cannot write RSS/delivery files.
No schedule, queue, database, API server, NAT gateway or always-running ECS service is deployed.

The existing GitHub publisher remains the production authority. The isolated operator test uses
separate destinations and a client that refuses operations outside those test prefixes. It adds
no IAM grant, changes no existing production secret, and does not give the AWS worker delivery writes.

## Components and permissions

| Component | Runs where / responsibility | Access |
|---|---|---|
| Public engine + public template | GitHub; reusable code and fictional starter | CI reads source; image workflow has temporary packages:write |
| Private editorial repository | GitHub; profiles, topics, approved scripts and engine pin | Owner/content CI; no private content baked into image |
| Operator + Terraform CLI | Trusted computer; review/apply infrastructure and submit jobs | Current operator authority is broad; workers do not inherit it |
| Public GHCR | Container registry outside the AWS boundary | Anonymous digest-pinned pulls; GitHub CI publishes |
| ECS/Fargate | ARM64, 0.5 vCPU / 1 GiB, non-root, read-only root, writable /work | No ingress; HTTPS egress through temporary public IPv4; finite task |
| Execution role | ECS bootstrap | Scoped CloudWatch stream/event writes; no ECR or selected secret grants |
| Application task role | Python process | Private S3 List/Get now; temporary conditional narration writes and regional Polly synthesis only after approval |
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

Deployed image: `worker-v0.1.0-rc.3`, source `95ae6b3f22d2ed9f5d1711b88746b237155750c2`,
public GHCR digest `sha256:0dd8fbb0dc3ab581290ad4cf72f71057ecddd2fb9759aaa5a4ea88e973138ef6`.
Documentation edits do not rebuild or replace that image.

Next: check the isolated feed on the owner's device, then prepare a minimal publish-only AWS
command and a reviewed single-writer production cutover. Do not add a scheduler or re-enable
narration for that check. Subsequent scheduling needs an agreed timezone, deadline, failure
notification and pause/recovery exercise. Keep editorial approval, deployment approval, IAM access,
spending allowance and production publication as distinct gates.

[Linear plan](personal-installation-plan.md) · [Terraform](terraform-worker.md) ·
[Publication test](isolated-publication.md) · [Speech adapters](speech-adapters.md)
