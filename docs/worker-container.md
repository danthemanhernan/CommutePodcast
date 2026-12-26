# Step 1 — a local worker container

The worker image packages the current CLI with Python 3.12, its frozen runtime dependencies and Debian ffmpeg/ffprobe. It runs one command and exits. It introduces no listener, queue, AWS deployment or paid-generation workflow. Follow the [linear installation plan](personal-installation-plan.md) before progressing to the AWS step.

## Build and check

Start Docker, then run from the engine checkout:

```sh
make container-build
make container-smoke
```

Alternatively, the smoke checker needs only a host Python interpreter:

```sh
python3 scripts/container_smoke.py --image commute-podcast:local-worker
```

The checker launches isolated containers with networking disabled, a read-only root filesystem, no added capabilities, no-new-privileges, and small writable tmpfs areas for `/tmp` and `/work`. It passes no credentials. It checks CLI planning and dry-run generation, external read-only configuration/script input, the existing `render-intake` paid opt-in guard, and runtime restrictions. A short locally synthesized tone is assembled and normalized with the real engine audio functions and inspected with ffprobe; its stage-series check remains a dry run with no storage client.

GitHub CI builds the same image and runs these checks on its Linux runner. The normal `make check` remains the engine lint/unit-test/plan/dry-run gate. Local containers and source tests complement one another; a dry run alone does not validate ffmpeg or AWS access.

## Configuration and input

The image contains only generic `container/podcast.toml` and the intentional public pilot fixture. The CLI entrypoint supplies the generic config. To select an installation-specific config, supply another `--config` before the subcommand; the later value overrides it:

```sh
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 \
  --tmpfs /work:rw,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700 \
  --mount type=bind,src=/absolute/path/to/readable-inputs,dst=/inputs,readonly \
  commute-podcast:local-worker \
  --config /inputs/podcast.toml plan /inputs/script.md
```

The runtime UID/GID is `10001:10001`. Mounted inputs must be readable by that identity; use synthetic examples for this offline check and choose an appropriate ownership/mount strategy for actual private inputs. Do not broaden permissions on private files just to satisfy an example. AWS jobs will fetch inputs using their scoped task identity rather than a host mount.

`/work` is scratch space. Local output in the default container is lost when it is removed unless intentionally mounted. Hosted intake/rendering already uses durable S3 checkpoints; later AWS acceptance must verify them on clean tasks. Runtime credentials are supplied only by the chosen deployment, never with Docker build arguments. Dotenv loading is disabled in the image, so secret injection is explicit.

## Packaging decisions

The Python and uv base images are pinned by manifest digest. Builder-only uv and package-build tools are excluded from the runtime stage; the application is installed non-editably in `/opt/venv`. The final process uses a non-root identity and an exec-form CLI entrypoint. The allowlisted `.dockerignore` and explicit COPY instructions exclude Git metadata, local environments, private profiles, recordings and `.env` from the build inputs.

Application dependencies are frozen by `uv.lock`. Debian packages and isolated build dependencies can change on a rebuild, so the build is not claimed to be bit-for-bit reproducible. Release deployment should pin the actual resulting image digest and record it with the job version. Updating the pinned base images and checking new ffmpeg packages is deliberate maintenance, not an automatic production upgrade.

The native laptop build exercises Linux arm64. CI exercises its native Linux amd64 runner. These checks do not establish successful Fargate networking, task permissions, secret injection, shutdown recovery, hard spending limits or production-job approval; those remain later gates.

## What to understand before Step 2

Explain why a container image is reusable code/dependencies rather than personal input or durable state; why a process can be non-root and have writable scratch with a read-only root; why an offline smoke check tests different behavior from a dry run; and why the image entrypoint can be used by either local Docker or an ECS task without rewriting orchestration.

## Distributing the image

Use the [public GHCR walkthrough](public-worker-image.md). Publication runs the offline smoke test before upload and records an immutable digest. Initial published images are Linux ARM64, matching the default Fargate installation.
