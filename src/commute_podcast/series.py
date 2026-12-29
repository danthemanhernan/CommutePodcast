"""Durable, scheduled publication of already-paid recordings. No speech dependency."""

from __future__ import annotations

import copy
import hashlib
import html
import json
import re
import tomllib
import uuid
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import format_datetime
from pathlib import Path
from typing import Any

from botocore.exceptions import ClientError

from commute_podcast.audio import validate_audio
from commute_podcast.config import ShowConfig
from commute_podcast.feed import ITUNES
from commute_podcast.feed_metadata import PODCAST, narration_script, write_transcript
from commute_podcast.publishing import HostingSettings


class SeriesError(RuntimeError):
    """A safe error whose text never includes storage locations or credentials."""


def _get(client: Any, settings: HostingSettings, key: str) -> tuple[bytes, str] | None:
    try:
        response = client.get_object(Bucket=settings.bucket, Key=f"{settings.prefix}/{key}")
        with response["Body"] as body:
            return body.read(), response["ETag"]
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") in {"NoSuchKey", "404", "NotFound"}:
            return None
        raise


def _find(client: Any, settings: HostingSettings, key: str) -> tuple[bytes, str] | None:
    """Distinguish missing objects with a prefix-scoped ListBucket policy."""
    exact = f"{settings.prefix}/{key}"
    prefix = exact.rsplit("/", 1)[0] + "/" if "/episodes/" in key else exact
    pages = client.get_paginator("list_objects_v2").paginate(Bucket=settings.bucket, Prefix=prefix)
    if any(item["Key"] == exact for page in pages for item in page.get("Contents", [])):
        result = _get(client, settings, key)
        if result is None:
            raise SeriesError("Private catalog item disappeared during read.")
        return result
    return None


def _put_once(client: Any, settings: HostingSettings, key: str, data: bytes, kind: str) -> None:
    """Identical imports are harmless; conflicting immutable data is never overwritten."""
    try:
        client.put_object(
            Bucket=settings.bucket,
            Key=f"{settings.prefix}/{key}",
            Body=data,
            ContentType=kind,
            CacheControl=(
                "public,max-age=31536000,immutable" if key.startswith("media/") else "no-store"
            ),
            IfNoneMatch="*",
        )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") not in {"PreconditionFailed", "412"}:
            raise
        existing = _get(client, settings, key)
        if existing is None or existing[0] != data:
            raise SeriesError("Immutable episode conflict; use a new episode ID.") from None


def _timestamp(value: str) -> datetime:
    result = datetime.fromisoformat(value)
    if result.tzinfo is None:
        raise SeriesError("Release timestamps must include a timezone offset.")
    return result.astimezone(UTC)


def _id(value: str) -> str:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value):
        raise SeriesError("Series and episode IDs must be lowercase letters, digits, and hyphens.")
    return value


def load_release_list(path: Path) -> tuple[str, list[dict]]:
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    series = _id(data["series"])
    records = data.get("episodes", [])
    seen: set[str] = set()
    for record in records:
        episode = _id(record["id"])
        if episode in seen or not record["title"].strip():
            raise SeriesError("Episode IDs must be unique and titles cannot be empty.")
        seen.add(episode)
        _timestamp(record["publish_at"])
        record["audio"] = path.parent / record["audio"]
    return series, records


def stage_series(
    release_list: Path,
    hosting: HostingSettings,
    state: HostingSettings,
    client: Any,
    *,
    dry_run: bool = False,
) -> dict[str, int]:
    """Validate every local input before uploads; commit each descriptor after its media."""
    series, releases = load_release_list(release_list)
    if hosting.bucket == state.bucket and (
        state.prefix == hosting.prefix or state.prefix.startswith(hosting.prefix + "/")
    ):
        raise SeriesError("Private state must be outside the feed's served prefix.")
    prepared = []
    for release in releases:
        audio = release["audio"]
        metadata = validate_audio(audio)
        duration = float(metadata["format"]["duration"])
        if not 0 < duration < float("inf"):
            raise SeriesError("Invalid recording duration.")
        content = audio.read_bytes()
        digest = hashlib.sha256(content).hexdigest()
        record = {
            "version": 1,
            "series": series,
            "id": release["id"],
            "title": release["title"],
            "publish_at": _timestamp(release["publish_at"]).isoformat(),
            "audio": digest,
            "length": len(content),
            "duration": round(duration),
            "base_url": hosting.base_url,
        }
        transcript = narration_script(audio)
        prepared.append((record, audio, transcript))
    if dry_run:
        return {"validated": len(prepared), "staged": 0}
    # Importing an existing recording never constructs a speech provider.
    from tempfile import TemporaryDirectory

    for record, audio, transcript in prepared:
        content = audio.read_bytes()
        if hashlib.sha256(content).hexdigest() != record["audio"]:
            raise SeriesError("Recording changed during staging; retry with the original file.")
        descriptor = f"series/{series}/episodes/{record['id']}.json"
        if transcript:
            with TemporaryDirectory() as temporary:
                folder = Path(temporary)
                name = write_transcript(folder, record["title"], transcript)
                record["transcript"] = name.removesuffix(".html")
                transcript_data = (folder / name).read_bytes()
        encoded = json.dumps(record, sort_keys=True).encode()
        existing = _find(client, state, descriptor)
        if existing is not None and existing[0] != encoded:
            raise SeriesError("Episode already staged with different content or release metadata.")
        _put_once(client, hosting, f"media/{record['audio']}.mp3", content, "audio/mpeg")
        if transcript:
            _put_once(
                client,
                hosting,
                f"media/transcripts/{record['transcript']}.html",
                transcript_data,
                "text/html; charset=utf-8",
            )
        _put_once(client, state, descriptor, encoded, "application/json")
    return {"validated": len(prepared), "staged": len(prepared)}


def _records(client: Any, state: HostingSettings, series: str) -> list[dict]:
    prefix = f"{state.prefix}/series/{_id(series)}/episodes/"
    records = []
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=state.bucket, Prefix=prefix):
        for item in page.get("Contents", []):
            key = item["Key"]
            if not key.endswith(".json"):
                continue
            result = _get(client, state, key.removeprefix(state.prefix + "/"))
            if result is None:
                raise SeriesError("A staged episode disappeared; restore private state.")
            record = json.loads(result[0])
            if (
                record["version"] != 1
                or record["series"] != series
                or key != prefix + _id(record["id"]) + ".json"
            ):
                raise SeriesError("Invalid staged episode descriptor.")
            records.append(record)
    return records


def render_series(records: list[dict], show: ShowConfig, hosting: HostingSettings) -> bytes:
    root = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(root, "channel")
    for tag, value in {
        "title": show.name,
        "link": hosting.base_url + "/feed.xml",
        "description": "Technical learning for your commute.",
        "language": "en-us",
        f"{{{ITUNES}}}author": show.author,
        f"{{{ITUNES}}}explicit": "false",
        f"{{{ITUNES}}}block": "Yes",
        f"{{{ITUNES}}}type": "episodic",
    }.items():
        ET.SubElement(channel, tag).text = value
    series_guid = uuid.uuid5(uuid.NAMESPACE_URL, f"commute-podcast/{records[0]['series']}")
    ET.SubElement(channel, f"{{{PODCAST}}}guid").text = str(series_guid)
    for record in sorted(records, key=lambda r: (r["publish_at"], r["id"]), reverse=True):
        if record["base_url"] != hosting.base_url:
            raise SeriesError("Staged episode belongs to another feed destination.")
        for field in ("audio", "transcript"):
            if field in record and not re.fullmatch(r"[0-9a-f]{64}", record[field]):
                raise SeriesError("Invalid staged media hash.")
        item = ET.SubElement(channel, "item")
        ET.SubElement(item, "title").text = record["title"]
        ET.SubElement(item, MANAGED).text = "true"
        description = ET.SubElement(item, "description")
        description.text = record["title"]
        identity = f"commute-podcast/{record['series']}/{record['id']}"
        ET.SubElement(
            item, "guid", {"isPermaLink": "false"}
        ).text = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, identity)}"
        ET.SubElement(item, "pubDate").text = format_datetime(_timestamp(record["publish_at"]))
        ET.SubElement(item, f"{{{ITUNES}}}duration").text = str(record["duration"])
        ET.SubElement(
            item,
            "enclosure",
            {
                "url": hosting.base_url + f"/media/{record['audio']}.mp3",
                "length": str(record["length"]),
                "type": "audio/mpeg",
            },
        )
        if "transcript" in record:
            transcript_url = hosting.base_url + f"/media/transcripts/{record['transcript']}.html"
            ET.SubElement(
                item,
                f"{{{PODCAST}}}transcript",
                {
                    "url": transcript_url,
                    "type": "text/html",
                    "language": "en",
                },
            )
            description.text = (
                f"<p>{html.escape(record['title'])}</p>"
                f'<p><a href="{html.escape(transcript_url, quote=True)}">'
                "Read the transcript</a></p>"
            )
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


MANAGED = "{urn:commute-podcast:series:1}managed"


def _retain_existing(previous: ET.Element, new_feed: bytes) -> bytes:
    """Preserve historical item XML and show metadata on the first series publication."""
    candidate = ET.fromstring(new_feed)
    old_channel = previous.find("channel")
    new_channel = candidate.find("channel")
    if old_channel is None or new_channel is None or previous.tag != "rss":
        raise SeriesError("Existing RSS is invalid; refusing to replace it.")
    marker = f"{{{PODCAST}}}guid"
    old_marker = old_channel.findtext(marker)
    new_marker = new_channel.findtext(marker)
    if old_marker not in {None, new_marker}:
        raise SeriesError("Existing feed belongs to another series; review the series ID.")
    new_items = {item.findtext("guid"): item for item in new_channel.findall("item")}
    old_items = old_channel.findall("item")
    old_ids = [item.findtext("guid") for item in old_items]
    if not all(old_ids) or len(old_ids) != len(set(old_ids)):
        raise SeriesError("Existing RSS has missing or duplicate GUIDs; review before publishing.")
    # An earlier same-series feed lacks per-item markers. Fail closed if its catalog is incomplete.
    marked = [item for item in old_items if item.findtext(MANAGED) == "true"]
    managed = marked or (old_items if old_marker == new_marker else [])
    if any(item.findtext("guid") not in new_items for item in managed):
        raise SeriesError("Catalog would remove a published series episode; restore state.")
    old_enclosures = {
        node.get("url"): item.findtext("guid")
        for item in old_items
        if (node := item.find("enclosure")) is not None
    }
    old_titles = {item.findtext("title"): item.findtext("guid") for item in old_items}
    for guid, item in new_items.items():
        enclosure = item.find("enclosure")
        if enclosure is None:
            raise SeriesError("New episode has no enclosure.")
        prior_guid = old_enclosures.get(enclosure.get("url")) or old_titles.get(
            item.findtext("title")
        )
        if prior_guid is not None and prior_guid != guid:
            raise SeriesError("Recording is already published under another GUID.")
    # Keep existing RSS bytes on a no-op; only rewrite when there is a real addition.
    unseen = [item for guid, item in new_items.items() if guid not in old_ids]
    if not unseen:
        return ET.tostring(previous, encoding="utf-8", xml_declaration=True)
    merged = copy.deepcopy(previous)
    channel = merged.find("channel")
    assert channel is not None
    if old_marker is None:
        ET.SubElement(channel, marker).text = new_marker
    # Mark historical same-series items when transitioning from the original publisher.
    for item in channel.findall("item"):
        if item.findtext("guid") in new_items and item.find(MANAGED) is None:
            ET.SubElement(item, MANAGED).text = "true"
    slot = next((i for i, child in enumerate(channel) if child.tag == "item"), len(channel))
    for index, item in enumerate(unseen):
        channel.insert(slot + index, item)
    return ET.tostring(merged, encoding="utf-8", xml_declaration=True)


def publish_series(
    series: str,
    show: ShowConfig,
    hosting: HostingSettings,
    state: HostingSettings,
    client: Any,
    *,
    check: bool = True,
    now: datetime | None = None,
) -> dict[str, int | bool]:
    """Read durable catalog on every run; compare-and-swap RSS only after media checks."""
    now = now or datetime.now(UTC)
    if now.tzinfo is None:
        raise SeriesError("Current time must include a timezone.")
    releases = _records(client, state, series)
    due = [r for r in releases if _timestamp(r["publish_at"]) <= now]
    previous = _find(client, hosting, "feed.xml")
    if previous:
        previous_root = ET.fromstring(previous[0])
    result = {"staged": len(releases), "due": len(due), "check": check, "updated": False}
    if not due:
        return result
    feed = render_series(due, show, hosting)
    if previous:
        feed = _retain_existing(previous_root, feed)
    for record in due:
        media = client.head_object(
            Bucket=hosting.bucket,
            Key=f"{hosting.prefix}/media/{record['audio']}.mp3",
        )
        if media["ContentLength"] != record["length"] or media["ContentType"] != "audio/mpeg":
            raise SeriesError("Staged audio metadata changed; restore the original recording.")
        if "transcript" in record:
            client.head_object(
                Bucket=hosting.bucket,
                Key=f"{hosting.prefix}/media/transcripts/{record['transcript']}.html",
            )
    if check or (
        previous
        and (
            previous[0] == feed
            or feed == ET.tostring(previous_root, encoding="utf-8", xml_declaration=True)
        )
    ):
        return result
    if previous:
        digest = hashlib.sha256(previous[0]).hexdigest()
        _put_once(client, state, f"backups/{digest}.xml", previous[0], "application/rss+xml")
    condition = {"IfMatch": previous[1]} if previous else {"IfNoneMatch": "*"}
    client.put_object(
        Bucket=hosting.bucket,
        Key=f"{hosting.prefix}/feed.xml",
        Body=feed,
        ContentType="application/rss+xml",
        CacheControl="public,max-age=60",
        **condition,
    )
    return {**result, "updated": True}
