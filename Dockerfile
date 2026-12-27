# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.10.4@sha256:4cac394b6b72846f8a85a7a0e577c6d61d4e17fe2ccee65d9451a8b3c9efb4ac AS uv
FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS builder

COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1
WORKDIR /build
COPY pyproject.toml uv.lock README.md LICENSE ./
COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable --python /usr/local/bin/python --no-cache

FROM python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2 AS runtime
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 worker \
    && useradd --uid 10001 --gid 10001 --no-create-home --home-dir /work \
       --shell /usr/sbin/nologin worker \
    && install -d -o 10001 -g 10001 -m 0700 /work
COPY --from=builder /opt/venv /opt/venv
COPY container/podcast.toml /opt/commute/podcast.toml
COPY examples/pilot.md /opt/commute/examples/pilot.md
ENV PATH="/opt/venv/bin:$PATH" \
    HOME=/work \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHON_DOTENV_DISABLED=1
VOLUME ["/work"]
WORKDIR /work
USER 10001:10001
ENTRYPOINT ["timeout", "--signal=TERM", "--kill-after=10s", "600s", "commute-podcast", "--config", "/opt/commute/podcast.toml"]
CMD ["--help"]
