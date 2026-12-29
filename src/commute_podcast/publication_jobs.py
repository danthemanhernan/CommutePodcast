"""Publish verified saved recordings; no narration or speech-control dependency."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from urllib.parse import urlsplit

from commute_podcast.config import ShowConfig
from commute_podcast.publishing import HostingSettings
from commute_podcast.series import publish_series, stage_series

MAX_AUDIO = 128 * 1024 * 1024
MAX_TEXT = 1024 * 1024
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SHA = re.compile(r"[0-9a-f]{64}")


class PublicationError(ValueError):
    """Callers report only the exception type, never private manifest contents."""


def require(condition: bool) -> None:
    if not condition:
        raise PublicationError("Saved-recording publication contract failed")


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def read(client: Any, state: HostingSettings, key: str, limit: int) -> bytes:
    response = client.get_object(Bucket=state.bucket, Key=f"{state.prefix}/{key}")
    try:
        data = response["Body"].read(limit + 1)
        require(len(data) <= limit)
        return data
    finally:
        response["Body"].close()


def _identifier(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= 100 and ID.fullmatch(value) is not None


def publish_job(
    client: Any,
    source: HostingSettings,
    hosting: HostingSettings,
    key: str,
    engine_revision: str,
    *,
    write: bool = False,
) -> dict:
    """Default: validate saved bytes/MP3 only. Write: immutable staging then conditional RSS.

    Hosting is operator/deployment configuration, never a URL or bucket supplied by the job.
    This entry point deliberately supports acceptance destinations only, until writer cutover.
    """
    require(re.fullmatch(r"publication-jobs/[0-9a-f]{64}\.json", key) is not None)
    require(source.bucket == hosting.bucket)
    target = hosting.prefix.rsplit("/acceptance/", 1)
    require(len(target) == 2 and bool(target[0]) and _identifier(target[1]))
    require(urlsplit(hosting.base_url).path == "/" + hosting.prefix)
    require(
        source.prefix != target[0]
        and not source.prefix.startswith(target[0] + "/")
        and not target[0].startswith(source.prefix + "/")
    )
    catalog = HostingSettings(
        "https://example.invalid", source.bucket, source.prefix + "/acceptance/" + target[1]
    )
    raw = read(client, source, key, 64 * 1024)
    job = json.loads(raw)
    require(key == "publication-jobs/" + hashlib.sha256(canonical(job)).hexdigest() + ".json")
    require(
        set(job)
        == {"version", "engine_revision", "target_id", "series", "episode", "show", "recording"}
    )
    require(type(job["version"]) is int and job["version"] == 1)
    require(re.fullmatch(r"[0-9a-f]{40}", engine_revision) is not None)
    require(job["engine_revision"] == engine_revision and job["target_id"] == target[1])
    require(_identifier(job["series"]))
    episode, recording, show = job["episode"], job["recording"], job["show"]
    require(set(episode) == {"id", "title", "publish_at"} and _identifier(episode["id"]))
    require(set(show) == {"name", "author"})
    require(
        all(
            isinstance(value, str) and 0 < len(value.strip()) <= 500
            for value in [episode["title"], show["name"], show["author"]]
        )
    )
    require(datetime.fromisoformat(episode["publish_at"]).tzinfo is not None)
    require(
        set(recording)
        == {
            "series",
            "episode",
            "audio_sha256",
            "audio_bytes",
            "transcript_sha256",
            "transcript_bytes",
        }
    )
    require(_identifier(recording["series"]) and _identifier(recording["episode"]))
    require(
        all(
            isinstance(recording[k + "_sha256"], str)
            and SHA.fullmatch(recording[k + "_sha256"]) is not None
            and type(recording[k + "_bytes"]) is int
            and 0 < recording[k + "_bytes"] <= limit
            for k, limit in [("audio", MAX_AUDIO), ("transcript", MAX_TEXT)]
        )
    )
    root = f"series/{recording['series']}/narration/{recording['episode']}"
    audio = read(client, source, root + "/finished.mp3", recording["audio_bytes"])
    text = read(client, source, root + "/transcript.txt", recording["transcript_bytes"])
    for name, data in [("audio", audio), ("transcript", text)]:
        require(len(data) == recording[name + "_bytes"])
        require(hashlib.sha256(data).hexdigest() == recording[name + "_sha256"])
    require(bool(text.decode("utf-8").strip()))
    with TemporaryDirectory() as temporary:
        folder = Path(temporary)
        (folder / "episode.mp3").write_bytes(audio)
        (folder / "episode.transcript.txt").write_bytes(text)
        releases = folder / "releases.toml"
        releases.write_text(
            "series = "
            + json.dumps(job["series"])
            + "\n[[episodes]]\n"
            + "\n".join(k + " = " + json.dumps(v) for k, v in episode.items())
            + '\naudio = "episode.mp3"\n',
            encoding="utf-8",
        )
        # Validate all bytes and the actual MP3 before any remote write.
        stage_series(releases, hosting, catalog, client, dry_run=True)
        result = {"status": "validated", "speech_requests": 0, "published": False, "updated": False}
        if write:
            stage_series(releases, hosting, catalog, client)
            published = publish_series(
                job["series"], ShowConfig(**show), hosting, catalog, client, check=False
            )
            result.update(
                status="published" if published["due"] else "staged",
                published=bool(published["due"]),
                updated=published["updated"],
            )
    return result
