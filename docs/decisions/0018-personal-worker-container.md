# 0018 — Package the personal worker as a finite CLI container

Status: accepted for the local worker slice. AWS provisioning and paid execution are separate gates.

The scope is one personal installation with a few jobs per day, shareable through public code/templates and reproducible infrastructure. Package the existing Python CLI and ffmpeg as a single non-root container that performs a command and exits. Preserve the SpeechProvider boundary and core orchestration rather than creating a separate platform-specific service.

Use digest-pinned Python/uv images, a multi-stage build and frozen runtime dependencies. Copy only the installed application environment, generic configuration and intentional public pilot into the runtime. Keep `.env`, Git metadata, profiles, originals, generated audio and credentials outside the build context. Disable implicit dotenv loading and inject runtime configuration/secrets through the selected deployment.

Verify the image without network access or credentials using a read-only root and bounded writable scratch. Exercise actual synthetic audio assembly/validation as well as CLI planning/dry runs. Add the image smoke check to CI; this is software verification, not the daily production execution host.

S3 remains the durable state/delivery baseline. A future manually launched ECS/Fargate task is the next cloud slice, described with Terraform after read-only inventory and reviewed resource/permission/cost planning. Do not provision an always-running service, queue, database, load balancer or agent API in this slice. Preserve the current production publisher until the AWS replacement passes isolated acceptance and an explicit single-publisher cutover is reviewed.

The image does not establish hard paid-request budgets, job authorization, unattended scheduling or termination recovery. Those must pass their own linear gates before activation. OS packages and isolated build tooling are not fully locked; deploy a recorded image digest rather than claiming rebuilds are bit-identical.
