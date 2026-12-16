import hashlib
import io
import json
import xml.etree.ElementTree as ET
from datetime import UTC, datetime

import pytest
from botocore.exceptions import ClientError

from commute_podcast.config import ShowConfig
from commute_podcast.publishing import HostingSettings
from commute_podcast.series import SeriesError, publish_series, stage_series

HOST = HostingSettings.parse("https://example.com/private", "s3://test-bucket/private")
STATE = HostingSettings.parse("https://example.com/private", "s3://test-bucket/state")
SHOW = ShowConfig("New series", "Dan")
NOW = datetime(2026, 12, 20, 14, tzinfo=UTC)


class MemoryS3:
    def __init__(self):
        self.objects = {}
        self.writes = []
        self.fail_feed = False
        self.race = False

    def get_object(self, *, Bucket, Key):
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        data, kind = self.objects[Key]
        return {"Body": io.BytesIO(data), "ETag": hashlib.sha256(data).hexdigest()}

    def head_object(self, *, Bucket, Key):
        data, kind = self.objects[Key]
        return {"ContentLength": len(data), "ContentType": kind}

    def put_object(self, *, Bucket, Key, Body, ContentType, **kwargs):
        previous = self.objects.get(Key)
        if (kwargs.get("IfNoneMatch") == "*" and previous) or (
            "IfMatch" in kwargs
            and (
                self.race
                or not previous
                or hashlib.sha256(previous[0]).hexdigest() != kwargs["IfMatch"]
            )
        ):
            raise ClientError({"Error": {"Code": "PreconditionFailed"}}, "PutObject")
        if self.fail_feed and Key.endswith("feed.xml"):
            raise RuntimeError("private location")
        self.writes.append(Key)
        self.objects[Key] = (Body, ContentType)

    def get_paginator(self, name):
        return self

    def paginate(self, *, Bucket, Prefix):
        # One object per page also exercises pagination.
        for key in sorted(self.objects):
            if key.startswith(Prefix):
                yield {"Contents": [{"Key": key}]}


def releases(tmp_path, monkeypatch, *, day="001", publish_at="2026-12-20T06:00:00-08:00"):
    monkeypatch.setattr(
        "commute_podcast.series.validate_audio", lambda _: {"format": {"duration": "3.5"}}
    )
    audio = tmp_path / f"day-{day}.mp3"
    audio.write_bytes(f"paid audio {day}".encode())
    audio.with_suffix(".transcript.txt").write_text(f"Existing transcript {day}")
    path = tmp_path / f"releases-{day}.toml"
    path.write_text(
        'series = "new-series"\n[[episodes]]\n'
        f'id = "day-{day}"\ntitle = "Day {day}"\n'
        f'publish_at = "{publish_at}"\naudio = "{audio.name}"\n'
    )
    return path


def run(client, **kwargs):
    return publish_series("new-series", SHOW, HOST, STATE, client, now=NOW, **kwargs)


def test_clean_runner_retry_retains_series_and_never_regenerates(tmp_path, monkeypatch):
    # Functions accept no provider; every run reconstructs state solely from S3.
    client = MemoryS3()
    first = releases(tmp_path, monkeypatch)
    stage_series(first, HOST, STATE, client)
    assert run(client, check=False)["updated"]
    first_feed = client.objects["private/feed.xml"][0]
    assert not run(client, check=False)["updated"]
    assert client.objects["private/feed.xml"][0] == first_feed
    writes = len(client.writes)
    stage_series(first, HOST, STATE, client)
    assert len(client.writes) == writes
    second = releases(tmp_path, monkeypatch, day="002")
    stage_series(second, HOST, STATE, client)
    run(client, check=False)
    root = ET.fromstring(client.objects["private/feed.xml"][0])
    assert len(root.findall("channel/item")) == 2
    assert len({n.text for n in root.findall("channel/item/guid")}) == 2
    first_id = ET.fromstring(first_feed).findtext("channel/item/guid")
    assert first_id in {n.text for n in root.findall("channel/item/guid")}
    assert any(k.startswith("state/backups/") for k in client.writes)


def test_read_only_and_future_release_do_not_write(tmp_path, monkeypatch):
    client = MemoryS3()
    stage_series(releases(tmp_path, monkeypatch), HOST, STATE, client)
    stage_series(
        releases(tmp_path, monkeypatch, day="002", publish_at="2026-12-21T06:00:00-08:00"),
        HOST,
        STATE,
        client,
    )
    client.writes.clear()
    result = run(client)
    assert result["due"] == 1
    assert result["staged"] == 2
    assert not client.writes
    run(client, check=False)
    assert len(ET.fromstring(client.objects["private/feed.xml"][0]).findall("channel/item")) == 1


def test_conflicting_import_preserves_paid_audio(tmp_path, monkeypatch):
    client = MemoryS3()
    path = releases(tmp_path, monkeypatch)
    stage_series(path, HOST, STATE, client)
    original = dict(client.objects)
    (tmp_path / "day-001.mp3").write_bytes(b"different recording")
    with pytest.raises(SeriesError, match="already staged"):
        stage_series(path, HOST, STATE, client)
    assert client.objects == original


def test_missing_or_corrupt_media_never_changes_feed(tmp_path, monkeypatch):
    client = MemoryS3()
    stage_series(releases(tmp_path, monkeypatch), HOST, STATE, client)
    run(client, check=False)
    previous = client.objects["private/feed.xml"]
    audio = next(k for k in client.objects if k.endswith(".mp3"))
    client.objects[audio] = (b"broken", "audio/mpeg")
    with pytest.raises(SeriesError, match="metadata changed"):
        run(client, check=False)
    assert client.objects["private/feed.xml"] == previous


def test_feed_failure_and_retry_keep_all_staged_media(tmp_path, monkeypatch):
    client = MemoryS3()
    stage_series(releases(tmp_path, monkeypatch), HOST, STATE, client)
    client.fail_feed = True
    with pytest.raises(RuntimeError):
        run(client, check=False)
    assert "private/feed.xml" not in client.objects
    client.fail_feed = False
    assert run(client, check=False)["updated"]


def test_catalog_loss_cannot_drop_published_new_series(tmp_path, monkeypatch):
    client = MemoryS3()
    for day in ["001", "002"]:
        stage_series(releases(tmp_path, monkeypatch, day=day), HOST, STATE, client)
    run(client, check=False)
    del client.objects["state/series/new-series/episodes/day-001.json"]
    with pytest.raises(SeriesError, match="remove a published"):
        run(client, check=False)


def test_concurrent_feed_change_is_not_overwritten(tmp_path, monkeypatch):
    client = MemoryS3()
    stage_series(releases(tmp_path, monkeypatch), HOST, STATE, client)
    run(client, check=False)
    previous = client.objects["private/feed.xml"]
    stage_series(releases(tmp_path, monkeypatch, day="002"), HOST, STATE, client)
    client.race = True
    with pytest.raises(ClientError):
        run(client, check=False)
    assert client.objects["private/feed.xml"] == previous


def test_dry_import_never_contacts_aws(tmp_path, monkeypatch):
    path = releases(tmp_path, monkeypatch)
    assert stage_series(path, HOST, STATE, None, dry_run=True) == {"validated": 1, "staged": 0}


def test_empty_queue_does_not_replace_feed():
    client = MemoryS3()
    assert run(client, check=False)["due"] == 0
    assert not client.writes


def test_naive_release_time_rejected_before_upload(tmp_path, monkeypatch):
    client = MemoryS3()
    path = releases(tmp_path, monkeypatch, publish_at="2026-12-20T06:00:00")
    with pytest.raises(SeriesError, match="timezone"):
        stage_series(path, HOST, STATE, client)
    assert not client.writes


def test_staging_descriptor_is_last(tmp_path, monkeypatch):
    client = MemoryS3()
    stage_series(releases(tmp_path, monkeypatch), HOST, STATE, client)
    assert client.writes[-1] == "state/series/new-series/episodes/day-001.json"
    record = json.loads(client.objects[client.writes[-1]][0])
    assert "transcript" in record


def test_failed_media_import_never_commits_descriptor(tmp_path, monkeypatch):
    client = MemoryS3()
    path = releases(tmp_path, monkeypatch)
    original = client.put_object

    def fail_transcript(**kwargs):
        if "/transcripts/" in kwargs["Key"]:
            raise RuntimeError("upload failed")
        return original(**kwargs)

    monkeypatch.setattr(client, "put_object", fail_transcript)
    with pytest.raises(RuntimeError):
        stage_series(path, HOST, STATE, client)
    assert not any("/episodes/" in key for key in client.objects)
    assert not run(client, check=False)["updated"]
    monkeypatch.setattr(client, "put_object", original)
    stage_series(path, HOST, STATE, client)
    assert run(client, check=False)["updated"]


def test_audio_and_rss_metadata_match_imported_recording(tmp_path, monkeypatch):
    client = MemoryS3()
    stage_series(releases(tmp_path, monkeypatch), HOST, STATE, client)
    run(client, check=False)
    item = ET.fromstring(client.objects["private/feed.xml"][0]).find("channel/item")
    enclosure = item.find("enclosure")
    key = enclosure.get("url").removeprefix("https://example.com/")
    data, kind = client.objects[key]
    assert hashlib.sha256(data).hexdigest() in key
    assert int(enclosure.get("length")) == len(data)
    assert enclosure.get("type") == kind == "audio/mpeg"
    assert item.findtext("title") == "Day 001"
    assert item.findtext("pubDate") == "Sun, 20 Dec 2026 14:00:00 +0000"
