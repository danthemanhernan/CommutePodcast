# Public worker image

> Current state: [installation status](current-status.md). Earlier registry migration evidence below is historical.
> The rc.3 Polly sample/full run and isolated saved-audio publication have since passed; spending is paused again.


The distribution path is:

```mermaid
flowchart LR
  Code[Public engine code] --> Checks[GitHub Actions checks]
  Checks --> GHCR[Public GHCR image]
  GHCR -->|Anonymous pull by digest| Worker[AWS ECS / Fargate]
  Private[Private S3 inputs and state] -->|Task role| Worker
  Worker --> Logs[CloudWatch logs]
```

GitHub Actions builds and publishes reusable software. It does not deploy subscribers' AWS
infrastructure, read their scripts or run their narration. Each installation runs its own Fargate
task with its own AWS permissions and private state.

## Publish once, install many times

1. Review a source commit. Run `make check` locally. Publish a `worker-v*` Git tag pointing to it;
   the dedicated workflow also supports manual runs after the workflow reaches the default branch.
2. The workflow runs source checks, builds on a native ARM64 runner, and runs the full offline
   container smoke test with networking disabled. Only a passing image is uploaded.
3. The publishing job has `contents: read` and `packages: write`, using its temporary GitHub token.
   It receives no AWS credentials, speech key or personal inputs. Other CI jobs retain their
   existing permissions. The image is tagged `sha-<full-source-commit>`, with source/revision labels.
4. GitHub initially creates packages as private. In the package settings, explicitly change the
   new worker package to **Public**. Verify an anonymous pull before sharing or deploying.
5. Copy the resulting `ghcr.io/owner/commute-podcast-worker@sha256:...` from the workflow summary.
   A commit tag is a convenient label; Terraform pins the digest because tags can be overwritten.

Initial images are **Linux ARM64**, matching the default AWS task. Set `cpu_architecture = "ARM64"`.
Do not choose X86_64 with an ARM64-only digest. Native amd64 images can be added when needed;
the first release avoids emulation, a matrix and multi-architecture manifest assembly.

## What is public

The Docker context allowlist admits only Python engine source, frozen dependency metadata,
license/readme, generic container config and the intentional public pilot fixture. Explicit COPY
instructions install these into a non-root runtime with ffmpeg. It excludes `.env`, `.git`, local
environments, private repositories, profiles, recordings and installation Terraform state. Neither
build arguments nor image layers receive runtime secrets. Public scripts already in the repository
are not implicitly copied into the image.

## Terraform changes

Set `image_repository` (default `ghcr.io/danthemanhernan/commute-podcast-worker`), `image_digest`,
and the corresponding full `engine_revision`. `image_digest = null` still creates no task.
The task definition uses that exact repository and digest without `repositoryCredentials`.
The execution role retains scoped log writes and any separately selected runtime secret grants;
ECR login and image-pull grants are removed. Task-role S3 access and hosting remain unchanged.

New installations create no ECR repository. For the existing installation, a Terraform `removed`
block with `destroy = false` relinquishes ownership of the old ECR repository without deleting
it or its images. Keep those images for rollback until the new route is accepted. This is a
deliberate retained resource, not an active second publication pipeline; later deletion is separate.

## Accept an existing installation

1. Confirm anonymous access to the published digest and run its offline smoke check.
2. Prepare a private Terraform plan using the current state, the new digest and matching source
   revision. Review it: task replacement, removal of ECR IAM grants, and forgetting ECR ownership
   are expected. S3, CloudFront, private S3 grants and networking must retain their behavior.
3. Apply the reviewed plan, then run only the read-only deployment/input-planning task. Require
   exit zero and a matching digest/source revision. No narration key or write grants are added.
4. Record the previous task definition and retain the old ECR image until acceptance. Terraform may deregister the old task revision; rollback can require re-registering that definition. Rolling back also requires
   restoring ECR execution-role pull permissions as well as choosing the old task/image.

Publication does not enable narration, scheduling or automatic installation upgrades. Each
installer deliberately chooses a verified digest. Private editorial engine pins must be updated
in a coordinated change; do not silently change an approved job's source identity.

Learning target: distinguish build/publish permissions from runtime permissions and explain why
a public code image can process private input without making the input public.

## Verified first release

`worker-v0.1.0-rc.1` published source `d85ce6c7e4b1d5cce98600be271d973267c9b589` as:

```text
ghcr.io/danthemanhernan/commute-podcast-worker@sha256:42032222221aca8337cf04b8d20eaabab1dd0e29c553dbc166c4ff46f9f1f709
```

[The publishing run](https://github.com/danthemanhernan/CommutePodcast/actions/runs/51998225768)
passed source checks (128 tests, one paid test skipped) and the offline ARM64 container smoke test.
An anonymous manifest request and a Docker pull with an empty registry configuration both passed.
The downloaded image passed the local offline smoke test as well. The personal installation's
read-only Fargate acceptance exited zero using that exact digest, verified allowed private reads
and denied an outside-prefix list attempt, and left zero running tasks. Terraform converged
without drift. Private content now pins the same engine source; scripts and profiles are unchanged.

The documented one-time visibility check is complete for this package: it is anonymously readable.
The image carries reusable code only. Narration, scheduling and publishing cutover remain gated.
Documentation-only commits after this release do not change its pinned source identity.

The historical next candidate was `worker-v0.1.0-rc.2`, adding default-read-only guarded cloud rendering. Use the exact source/digest and no-spend acceptance evidence in [Step 4](guarded-cloud-render.md#verified-no-spend-acceptance) for the current installation.
