import copy
import hashlib
import json
import sys

import pytest
from test_series import MemoryS3

from commute_podcast.cli import main
from commute_podcast.publication_jobs import PublicationError, canonical, publish_job
from commute_podcast.publishing import HostingSettings

SOURCE = HostingSettings("https://example.invalid", "test-bucket", "state")
HOST = HostingSettings(
    "https://example.com/delivery/acceptance/test", "test-bucket", "delivery/acceptance/test"
)
REVISION = "a" * 40


@pytest.fixture
def saved(monkeypatch):
    monkeypatch.setattr(
        "commute_podcast.series.validate_audio", lambda _: {"format": {"duration": "3.5"}}
    )
    monkeypatch.setattr(
        "commute_podcast.cli.create_speech_provider",
        lambda *a, **k: pytest.fail("Publish-only constructed a speech provider"),
    )
    client = MemoryS3()
    audio, text = b"existing approved MP3", b"Existing requested narration text"
    job = {
        "version": 1,
        "engine_revision": REVISION,
        "target_id": "test",
        "series": "publish-acceptance",
        "episode": {"id": "day-001", "title": "Saved lesson", "publish_at": "2026-01-01T00:00:00Z"},
        "show": {"name": "Acceptance", "author": "Example"},
        "recording": {
            "series": "render-acceptance",
            "episode": "day-001",
            "audio_sha256": hashlib.sha256(audio).hexdigest(),
            "audio_bytes": len(audio),
            "transcript_sha256": hashlib.sha256(text).hexdigest(),
            "transcript_bytes": len(text),
        },
    }
    for name, data in [("finished.mp3", audio), ("transcript.txt", text)]:
        client.objects["state/series/render-acceptance/narration/day-001/" + name] = (
            data,
            "unused",
        )
    client.objects["delivery/feed.xml"] = (b"production must not change", "application/rss+xml")
    client.objects["state/controls/speech-ledger.json"] = (b"durable ledger", "application/json")
    client.objects["state/controls/speech-policy.json"] = (b'{"enabled":false}', "application/json")
    return client, job


def store(client, job):
    key = "publication-jobs/" + hashlib.sha256(canonical(job)).hexdigest() + ".json"
    client.objects["state/" + key] = (canonical(job), "application/json")
    return key


def run(client, key, **kwargs):
    return publish_job(client, SOURCE, HOST, key, REVISION, **kwargs)


def test_default_validates_saved_audio_without_writes_or_controls(saved):
    client, job = saved
    key = store(client, job)
    before = copy.deepcopy(client.objects)
    assert run(client, key) == {
        "status": "validated",
        "speech_requests": 0,
        "published": False,
        "updated": False,
    }
    assert client.objects == before and not client.writes


def test_clean_worker_publish_and_repeat_preserve_production_controls_and_guid(saved):
    client, job = saved
    key = store(client, job)
    before = copy.deepcopy(client.objects)
    assert run(client, key, write=True)["updated"] is True
    feed = client.objects[HOST.prefix + "/feed.xml"]
    fresh = MemoryS3()
    fresh.objects = copy.deepcopy(client.objects)
    assert run(fresh, key, write=True) == {
        "status": "published",
        "speech_requests": 0,
        "published": True,
        "updated": False,
    }
    assert fresh.objects[HOST.prefix + "/feed.xml"] == feed and not fresh.writes
    for k, value in before.items():
        assert fresh.objects[k] == value
    assert all(
        k.startswith(HOST.prefix + "/") or k.startswith("state/acceptance/test/series/")
        for k in client.writes
    )


def test_publication_failure_then_fresh_retry_never_renders_or_replaces_media(saved):
    client, job = saved
    key = store(client, job)
    client.fail_feed = True
    with pytest.raises(RuntimeError):
        run(client, key, write=True)
    previous = copy.deepcopy(client.objects)
    fresh = MemoryS3()
    fresh.objects = previous
    assert run(fresh, key, write=True)["updated"]
    assert fresh.writes == [HOST.prefix + "/feed.xml"]


@pytest.mark.parametrize(
    "field",
    ["audio_sha256", "audio_bytes", "transcript_sha256", "transcript_bytes", "series", "episode"],
)
def test_invalid_or_mismatched_saved_recording_fails_before_writes(saved, field):
    client, job = saved
    job["recording"][field] = (
        "../escape"
        if field in {"series", "episode"}
        else (1 if field.endswith("bytes") else "b" * 64)
    )
    key = store(client, job)
    with pytest.raises(PublicationError):
        run(client, key, write=True)
    assert not client.writes


@pytest.mark.parametrize("change", ["manifest", "engine", "target", "timezone"])
def test_job_identity_and_metadata_are_verified_before_writes(saved, change):
    client, job = saved
    key = store(client, job)
    if change == "engine":
        job["engine_revision"] = "b" * 40
    elif change == "target":
        job["target_id"] = "production"
    elif change == "timezone":
        job["episode"]["publish_at"] = "2026-01-01T00:00:00"
    else:
        job["episode"]["title"] = "tampered"
    if change == "manifest":
        client.objects["state/" + key] = (canonical(job), "application/json")
    else:
        key = store(client, job)
    with pytest.raises(PublicationError):
        run(client, key, write=True)
    assert not client.writes


@pytest.mark.parametrize(
    "destination",
    [
        HostingSettings("https://example.com/delivery", "test-bucket", "delivery"),
        HostingSettings(
            "https://example.com/delivery/acceptance/test", "other-bucket", HOST.prefix
        ),
        HostingSettings("https://example.com/wrong", "test-bucket", HOST.prefix),
        HostingSettings(
            "https://example.com/state/acceptance/test", "test-bucket", "state/acceptance/test"
        ),
    ],
)
def test_production_or_unsafe_destination_is_rejected(saved, destination):
    client, job = saved
    with pytest.raises(PublicationError):
        publish_job(client, SOURCE, destination, store(client, job), REVISION, write=True)
    assert not client.writes


def test_missing_recording_cannot_fall_back_to_narration(saved):
    from botocore.exceptions import ClientError

    client, job = saved
    del client.objects["state/series/render-acceptance/narration/day-001/finished.mp3"]
    with pytest.raises(ClientError):
        run(client, store(client, job), write=True)
    assert not client.writes


def test_cli_is_cloud_allowlisted_preflight_default_and_sanitizes_failure(
    saved, monkeypatch, capsys
):
    client, job = saved
    key = store(client, job)
    for k, v in {
        "AWS_EXECUTION_ENV": "AWS_ECS_FARGATE",
        "PODCAST_CHECK_BUCKET": SOURCE.bucket,
        "PODCAST_CHECK_PREFIX": SOURCE.prefix,
        "PODCAST_PUBLISH_BASE_URL": HOST.base_url,
        "PODCAST_PUBLISH_S3_URI": "s3://" + HOST.bucket + "/" + HOST.prefix,
        "PODCAST_ENGINE_REVISION": REVISION,
    }.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr("commute_podcast.cli.create_s3_client", lambda: client)
    monkeypatch.setattr(
        sys, "argv", ["commute-podcast", "--config", "missing", "publish-job", "--job-key", key]
    )
    main()
    assert json.loads(capsys.readouterr().out)["status"] == "validated" and not client.writes
    monkeypatch.setenv("PODCAST_PUBLISH_BASE_URL", "private-invalid-url")
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    assert json.loads(capsys.readouterr().out) == {"status": "failed", "error_type": "ValueError"}


def test_first_feed_uses_scoped_listing_instead_of_reading_a_missing_key(saved):
    from botocore.exceptions import ClientError

    client, job = saved
    original_get = client.get_object

    def scoped_get(**kwargs):
        if kwargs["Key"] not in client.objects:
            raise ClientError({"Error": {"Code": "AccessDenied"}}, "GetObject")
        return original_get(**kwargs)

    client.get_object = scoped_get
    assert run(client, store(client, job), write=True)["updated"]
