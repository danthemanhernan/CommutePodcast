from __future__ import annotations

import copy
import json
import subprocess
from io import BytesIO
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from commute_podcast.input_jobs import InputError, canonical, plan_job, prepare_job, submit_job
from commute_podcast.publishing import HostingSettings

IMAGE = "sha256:" + "a" * 64
REVISION = "b" * 40
PROFILE = """schema_version = 1
[listener]
id = "engineer"
display_name = "Example"
audience = "Engineers"
learning_goals = ["Understand jobs"]
target_minutes = 20
[delivery]
timezone = ""
ready_by_local = ""
"""
SCRIPT = (
    b"# Day 001: A fixture\n\n## Narration\n\n"
    b"A fictional lesson about durable work and explicit boundaries.\n\n"
    b"## Show notes\n\nFixture, not a production lesson.\n"
)


class Storage:
    def __init__(self):
        self.objects = {}
        self.puts = 0

    def put_object(self, *, Bucket, Key, Body, IfNoneMatch, **kwargs):
        assert IfNoneMatch == "*"
        if Key in self.objects:
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        self.objects[Key] = Body
        self.puts += 1

    def get_object(self, *, Bucket, Key):
        return {"Body": BytesIO(self.objects[Key]), "ETag": "fixture"}


@pytest.fixture
def content(tmp_path):
    for folder in ["topics", "profiles", "sources", "scripts/approved"]:
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "profiles/listener.toml").write_text(PROFILE)
    (tmp_path / "sources/notes.md").write_text("Explicit fixture provenance.")
    (tmp_path / "scripts/approved/2026-01-01-day-001-fixture.md").write_bytes(SCRIPT)
    (tmp_path / "podcast.toml").write_bytes(Path("container/podcast.toml").read_bytes())
    (tmp_path / "engine.toml").write_text(
        f'[engine]\nrepository="example/engine"\nrevision="{REVISION}"\n'
    )
    (tmp_path / "topics/backlog.toml").write_text("""schema_version=1
[[topics]]
id="fixture"
title="A fixture"
profile="engineer"
status="approved"
source_notes="sources/notes.md"
script="scripts/approved/2026-01-01-day-001-fixture.md"
""")

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    git("init", "-q")
    git("add", ".")
    git(
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "-qm",
        "Fixture",
    )
    return tmp_path


def staged(content):
    job, script = prepare_job(content, "fixture", "acceptance", IMAGE)
    storage = Storage()
    state = HostingSettings.parse("https://example.invalid", "s3://example-private/private")
    key = submit_job(storage, state, job, script)
    return job, script, storage, state, key


def test_duplicate_submission_and_clean_worker_preserve_identity(content):
    job, script, storage, state, key = staged(content)
    duplicate, _ = prepare_job(content, "fixture", "acceptance", IMAGE)
    assert duplicate == job
    assert submit_job(storage, state, duplicate, script) == key
    assert storage.puts == 3  # Original, receipt, job; duplicates are compared, never overwritten.
    result = plan_job(storage, state, key, REVISION, IMAGE)
    assert result["job_id"] == job["job_id"] and result["original_verified"]
    assert result["words"] > 0 and result["chunks"] > 0
    assert result["speech_requests"] == 0 and not result["published"]
    assert plan_job(storage, state, key, REVISION, IMAGE) == result
    assert storage.puts == 3  # Worker is read-only.
    assert "A fictional lesson" not in json.dumps(result)


@pytest.mark.parametrize("change", ["profile", "source", "receipt"])
def test_tampered_payload_or_original_is_rejected(content, change):
    job, _, storage, state, key = staged(content)
    if change == "profile":
        changed = copy.deepcopy(job)
        changed["inputs"]["profile"] += "\n# altered"
        storage.objects[f"{state.prefix}/{key}"] = canonical(changed)
    elif change == "source":
        name = next(k for k in storage.objects if "/sources/" in k)
        storage.objects[name] += b"\nAltered"
    else:
        name = next(k for k in storage.objects if "/inbox/" in k)
        storage.objects[name] = b"{}"
    with pytest.raises((InputError, ValueError)):
        plan_job(storage, state, key, REVISION, IMAGE)


@pytest.mark.parametrize("revision,image", [("c" * 40, IMAGE), (REVISION, "sha256:" + "c" * 64)])
def test_wrong_runtime_release_is_rejected(content, revision, image):
    _, _, storage, state, key = staged(content)
    with pytest.raises(InputError):
        plan_job(storage, state, key, revision, image)


def test_dirty_or_unapproved_content_is_rejected(content):
    path = content / "topics/backlog.toml"
    original = path.read_text()
    path.write_text(original.replace('status="approved"', 'status="drafting"'))
    with pytest.raises(InputError):
        prepare_job(content, "fixture", "acceptance", IMAGE)
    path.write_text(original)
    with (content / "profiles/listener.toml").open("a") as f:
        f.write("\n# uncommitted")
    with pytest.raises(InputError):
        prepare_job(content, "fixture", "acceptance", IMAGE)


def test_job_key_cannot_escape_private_job_namespace(content):
    _, _, storage, state, _ = staged(content)
    with pytest.raises(InputError):
        plan_job(storage, state, "../delivery/feed.xml", REVISION, IMAGE)
