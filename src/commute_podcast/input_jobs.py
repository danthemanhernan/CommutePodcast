"""Versioned approved inputs for planning and guarded private narration."""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import tomllib
from dataclasses import asdict, replace
from datetime import time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from commute_podcast.chunking import chunk_script
from commute_podcast.config import AppConfig, load_config
from commute_podcast.episode import apply_pronunciation_replacements, estimate_minutes
from commute_podcast.intake import Script, digest, intake_script, render_intake
from commute_podcast.publishing import HostingSettings
from commute_podcast.series import _put_once

MAX_JOB = 2_000_000
IDENTIFIER = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
REVISION = re.compile(r"[0-9a-f]{40}")
IMAGE = re.compile(r"sha256:[0-9a-f]{64}")


class InputError(ValueError):
    """Private input validation failed; callers log only the exception type."""


def require(condition: bool) -> None:
    if not condition:
        raise InputError("Approved input contract failed")


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def profile(raw: str) -> dict:
    data = tomllib.loads(raw)
    require(set(data) == {"schema_version", "listener", "delivery"} and data["schema_version"] == 1)
    listener = data["listener"]
    require(set(listener) == {"id", "display_name", "audience", "learning_goals", "target_minutes"})
    require(isinstance(listener["id"], str) and IDENTIFIER.fullmatch(listener["id"]) is not None)
    require(
        all(
            isinstance(listener[k], str) and listener[k].strip()
            for k in ["display_name", "audience"]
        )
    )
    require(isinstance(listener["learning_goals"], list) and bool(listener["learning_goals"]))
    require(all(isinstance(x, str) and x.strip() for x in listener["learning_goals"]))
    require(type(listener["target_minutes"]) is int and 1 <= listener["target_minutes"] <= 120)
    delivery = data["delivery"]
    require(set(delivery) == {"timezone", "ready_by_local"})
    zone, ready = delivery["timezone"], delivery["ready_by_local"]
    require(isinstance(zone, str) and isinstance(ready, str) and bool(zone) == bool(ready))
    if zone:
        ZoneInfo(zone)
        require(re.fullmatch(r"\d{2}:\d{2}", ready) is not None)
        time.fromisoformat(ready)
    return listener


def local_file(root: Path, relative: str) -> Path:
    require(isinstance(relative, str) and not Path(relative).is_absolute())
    path = (root / relative).resolve()
    require(path.is_relative_to(root.resolve()) and path.is_file())
    return path


def prepare_job(root: Path, topic_id: str, series: str, image_digest: str) -> tuple[dict, Path]:
    """Select committed approved files; keep exact script bytes in existing intake."""
    root = root.resolve()
    require(IDENTIFIER.fullmatch(series) is not None and IMAGE.fullmatch(image_digest) is not None)
    matches = []
    for path in sorted((root / "topics").glob("*.toml")):
        data = tomllib.loads(path.read_text())
        require(data.get("schema_version") == 1)
        matches.extend((path, t) for t in data["topics"] if t["id"] == topic_id)
    require(len(matches) == 1)
    topic_path, topic = matches[0]
    require(set(topic) == {"id", "title", "profile", "status", "source_notes", "script"})
    require(topic["status"] == "approved")
    script_path = local_file(root, topic["script"])
    require(script_path.is_relative_to((root / "scripts/approved").resolve()))
    script, _ = Script.parse(script_path.name, script_path.read_bytes())
    notes_path = local_file(root, topic["source_notes"])
    selected = []
    for path in (root / "profiles").glob("*.toml"):
        raw = path.read_bytes().decode()
        if profile(raw)["id"] == topic["profile"]:
            selected.append((path, raw))
    require(len(selected) == 1)
    profile_path, profile_raw = selected[0]
    config_path = local_file(root, "podcast.toml")
    engine_path = local_file(root, "engine.toml")
    engine = tomllib.loads(engine_path.read_text())["engine"]
    require(REVISION.fullmatch(engine["revision"]) is not None)
    files = [topic_path, profile_path, script_path, notes_path, config_path, engine_path]
    relative = [str(x.relative_to(root)) for x in files]
    subprocess.run(
        ["git", "-C", str(root), "ls-files", "--error-unmatch", "--", *relative],
        check=True,
        capture_output=True,
    )
    changed = subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain", "--", *relative]
    )
    require(not changed)
    for path, name in zip(files, relative, strict=True):
        require(
            path.read_bytes()
            == subprocess.check_output(["git", "-C", str(root), "show", "HEAD:" + name])
        )
    revision = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    payload = {
        "profile": profile_raw,
        "config": config_path.read_bytes().decode(),
        "source_notes": notes_path.read_bytes().decode(),
    }
    identity = {
        "content_revision": revision,
        "engine_revision": engine["revision"],
        "image_digest": image_digest,
        "series": series,
        "topic_id": topic_id,
        "source": asdict(script),
        "hashes": {k: digest(value.encode()) for k, value in payload.items()},
    }
    job = {
        "schema_version": 1,
        "purpose": "approved-input-plan",
        "identity": identity,
        "inputs": payload,
        "job_id": digest(canonical(identity)),
    }
    validate_job(job, engine["revision"], image_digest)
    require(len(canonical(job)) <= MAX_JOB)
    return job, script_path


def validate_job(job: dict, engine_revision: str, image_digest: str) -> dict:
    require(set(job) == {"schema_version", "purpose", "identity", "inputs", "job_id"})
    require(job["schema_version"] == 1 and job["purpose"] == "approved-input-plan")
    identity = job["identity"]
    require(
        set(identity)
        == {
            "content_revision",
            "engine_revision",
            "image_digest",
            "series",
            "topic_id",
            "source",
            "hashes",
        }
    )
    require(REVISION.fullmatch(identity["content_revision"]) is not None)
    require(
        REVISION.fullmatch(engine_revision) is not None
        and IMAGE.fullmatch(image_digest) is not None
    )
    require(
        identity["engine_revision"] == engine_revision and identity["image_digest"] == image_digest
    )
    require(
        IDENTIFIER.fullmatch(identity["series"]) is not None
        and IDENTIFIER.fullmatch(identity["topic_id"]) is not None
    )
    require(job["job_id"] == digest(canonical(identity)))
    require(set(job["inputs"]) == set(identity["hashes"]) == {"profile", "config", "source_notes"})
    require(
        all(
            isinstance(value, str) and digest(value.encode()) == identity["hashes"][key]
            for key, value in job["inputs"].items()
        )
    )
    return profile(job["inputs"]["profile"])


def submit_job(client: Any, state: HostingSettings, job: dict, script_path: Path) -> str:
    """Trusted operator writes; the worker itself still has no PutObject grant."""
    validate_job(job, job["identity"]["engine_revision"], job["identity"]["image_digest"])
    require(len(canonical(job)) <= MAX_JOB)
    script = intake_script(client, state, job["identity"]["series"], script_path)
    require(asdict(script) == job["identity"]["source"])
    key = f"jobs/{job['job_id']}.json"
    _put_once(client, state, key, canonical(job), "application/json")
    return key


def read_private(client: Any, state: HostingSettings, key: str, limit: int) -> bytes:
    response = client.get_object(Bucket=state.bucket, Key=f"{state.prefix}/{key}")
    try:
        data = response["Body"].read(limit + 1)
        require(len(data) <= limit)
        return data
    finally:
        response["Body"].close()


def _verified_job(
    client: Any, state: HostingSettings, key: str, engine_revision: str, image_digest: str
) -> tuple[dict, AppConfig, str]:
    require(re.fullmatch(r"jobs/[0-9a-f]{64}\.json", key) is not None)
    job = json.loads(read_private(client, state, key, MAX_JOB))
    validate_job(job, engine_revision, image_digest)
    require(key == f"jobs/{job['job_id']}.json")
    identity = job["identity"]
    original = Script(**identity["source"])
    root = f"series/{identity['series']}"
    receipt = json.loads(
        read_private(client, state, f"{root}/inbox/{original.episode_id}.json", 20_000)
    )
    require(receipt == asdict(original))
    raw = read_private(client, state, f"{root}/sources/{original.sha256}.md", 1_000_000)
    parsed, narration = Script.parse(original.filename, raw)
    require(parsed == original)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "podcast.toml"
        path.write_text(job["inputs"]["config"])
        config = load_config(path)
        config = replace(
            config,
            generation=replace(config.generation, output_directory=Path(folder) / "episodes"),
        )
        narration = apply_pronunciation_replacements(
            narration, config.generation.pronunciation_replacements
        )
    return job, config, narration


def plan_job(
    client: Any, state: HostingSettings, key: str, engine_revision: str, image_digest: str
) -> dict:
    job, config, narration = _verified_job(client, state, key, engine_revision, image_digest)
    listener = profile(job["inputs"]["profile"])
    chunks = chunk_script(
        narration,
        target=config.generation.target_chunk_characters,
        maximum=config.generation.max_chunk_characters,
    )
    return {
        "status": "validated",
        "job_id": job["job_id"],
        "original_verified": True,
        "words": len(narration.split()),
        "chunks": len(chunks),
        "target_minutes": listener["target_minutes"],
        "estimated_minutes": round(estimate_minutes(narration), 1),
        "speech_requests": 0,
        "published": False,
    }


def render_job(
    client: Any,
    state: HostingSettings,
    key: str,
    engine_revision: str,
    image_digest: str,
    *,
    allow_paid: bool = False,
    factory=None,
) -> dict:
    """Default is read-only preflight; opt-in rendering writes private artifacts only."""
    job, config, _ = _verified_job(client, state, key, engine_revision, image_digest)
    identity = job["identity"]
    result = render_intake(
        client,
        None,
        state,
        identity["series"],
        identity["source"]["episode_id"],
        config,
        stage=False,
        allow_paid=allow_paid,
        expected_source=Script(**identity["source"]),
        **({"factory": factory} if factory is not None else {}),
    )
    # Never log titles, private keys, profile bodies or source text.
    return {"job_id": job["job_id"], **{k: v for k, v in result.items() if k != "episode_id"}}
