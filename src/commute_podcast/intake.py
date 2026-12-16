"""Immutable transcript intake and resumable narration for the existing series publisher."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, time
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from botocore.exceptions import ClientError

from commute_podcast.audio import validate_audio
from commute_podcast.config import AppConfig, VoiceConfig
from commute_podcast.episode import apply_pronunciation_replacements, generate_episode
from commute_podcast.feed_metadata import EPISODE_TIMEZONE
from commute_podcast.providers import OpenAITTSProvider
from commute_podcast.publishing import HostingSettings
from commute_podcast.series import SeriesError, _find, _get, _id, _put_once, stage_series

NAME = re.compile(r"(\d{4}-\d{2}-\d{2})-(day-\d{3})-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
DISCLOSURE = "This episode is narrated using an AI-generated voice."


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Script:
    filename: str
    episode_id: str
    date: str
    sha256: str
    size: int
    title: str

    @classmethod
    def parse(cls, filename: str, data: bytes) -> tuple[Script, str]:
        match = NAME.fullmatch(filename)
        if not match or not 0 < len(data) <= 1_000_000:
            raise SeriesError("Expected a dated Day NNN Markdown attachment.")
        day, episode = match.groups()
        date.fromisoformat(day)
        text = data.decode("utf-8")
        title = re.match(r"^# ([^\r\n]+)", text)
        narration = list(re.finditer(r"(?mi)^## Narration[ \t]*\r?$", text))
        if (
            not title
            or not re.search(r"\b" + episode.replace("-", " ") + r"\b", title[1], re.I)
            or len(narration) != 1
        ):
            raise SeriesError("Transcript needs a matching title and one Narration section.")
        rest = text[narration[0].end() :]
        spoken, *notes = re.split(r"(?m)^##[ \t]+", rest, maxsplit=1)
        if not spoken.strip() or not notes or not notes[0].lower().startswith("show notes"):
            raise SeriesError("Transcript needs separated narration and show notes.")
        return (
            cls(filename, episode, day, digest(data), len(data), title[1]),
            DISCLOSURE + "\n\n" + spoken.strip(),
        )


def verify_private(hosting: HostingSettings, state: HostingSettings) -> None:
    if hosting.bucket == state.bucket and (
        state.prefix == hosting.prefix or state.prefix.startswith(hosting.prefix + "/")
    ):
        raise SeriesError("Private state must be outside the feed's served prefix.")


def _root(series: str) -> str:
    return f"series/{_id(series)}"


def intake_script(client: Any, state: HostingSettings, series: str, path: Path) -> Script:
    raw = path.read_bytes()
    script, _ = Script.parse(path.name, raw)
    root = _root(series)
    # Exact bytes first; only the immutable receipt makes the script available to narration.
    _put_once(client, state, f"{root}/sources/{script.sha256}.md", raw, "text/markdown")
    _put_once(
        client,
        state,
        f"{root}/inbox/{script.episode_id}.json",
        json.dumps(asdict(script), sort_keys=True).encode(),
        "application/json",
    )
    return script


def next_due(
    client: Any,
    state: HostingSettings,
    series: str,
    *,
    now: datetime | None = None,
) -> str | None:
    root = _root(series)
    prefix = f"{state.prefix}/{root}/inbox/"
    day = (now or datetime.now(EPISODE_TIMEZONE)).astimezone(EPISODE_TIMEZONE).date()
    candidates = []
    pages = client.get_paginator("list_objects_v2").paginate(Bucket=state.bucket, Prefix=prefix)
    for page in pages:
        for item in page.get("Contents", []):
            name = item["Key"].removeprefix(prefix)
            if not re.fullmatch(r"day-\d{3}\.json", name):
                continue
            value = _get(client, state, f"{root}/inbox/{name}")
            if value is None:
                raise SeriesError("A queued transcript disappeared.")
            record = Script(**json.loads(value[0]))
            if record.episode_id + ".json" != name:
                raise SeriesError("Transcript receipt does not match its episode ID.")
            if date.fromisoformat(record.date) <= day:
                candidates.append((record.date, record.episode_id))
    for _, episode in sorted(candidates):
        if _find(client, state, f"{root}/episodes/{episode}.json") is None:
            return episode
    return None


class CheckpointSpeech:
    """Store validated chunks privately; never re-request an ambiguous in-flight charge."""

    def __init__(self, client: Any, state: HostingSettings, root: str, factory=OpenAITTSProvider):
        self.client, self.state, self.root, self.factory = client, state, root, factory
        self.provider = None
        self.reused = 0
        self.requested = 0

    def synthesize(self, text: str, destination: Path, config: VoiceConfig) -> None:
        key = digest(json.dumps([text, asdict(config)], sort_keys=True).encode())
        base = f"{self.root}/chunks/{key}"
        cached = _find(self.client, self.state, base + ".audio")
        if cached is not None:
            destination.write_bytes(cached[0])
            validate_audio(destination)
            self.reused += 1
            return
        if self.provider is None:
            self.provider = self.factory()
        try:
            self.client.put_object(
                Bucket=self.state.bucket,
                Key=f"{self.state.prefix}/{base}.claim",
                Body=b"speech-request-reserved",
                ContentType="text/plain",
                IfNoneMatch="*",
            )
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in {
                "PreconditionFailed",
                "412",
                "ConditionalRequestConflict",
                "409",
            }:
                raise SeriesError(
                    "A speech request may already have been charged. Reconcile before retrying."
                ) from None
            raise
        self.requested += 1
        self.provider.synthesize(text, destination, config)
        validate_audio(destination)
        _put_once(
            self.client,
            self.state,
            base + ".audio",
            destination.read_bytes(),
            "application/octet-stream",
        )


def render_intake(
    client: Any,
    hosting: HostingSettings,
    state: HostingSettings,
    series: str,
    episode: str,
    config: AppConfig,
    *,
    factory=OpenAITTSProvider,
) -> dict:
    verify_private(hosting, state)
    root = _root(series)
    episode = _id(episode)
    receipt = _find(client, state, f"{root}/inbox/{episode}.json")
    if receipt is None:
        raise SeriesError("No verified transcript for this episode.")
    stored = Script(**json.loads(receipt[0]))
    source = _get(client, state, f"{root}/sources/{stored.sha256}.md")
    if source is None:
        raise SeriesError("The original Markdown attachment is missing.")
    script, narration = Script.parse(stored.filename, source[0])
    if script != stored or script.episode_id != episode:
        raise SeriesError("Transcript metadata or content hash does not match.")
    descriptor = _find(client, state, f"{root}/episodes/{episode}.json")
    if descriptor is not None:
        return {
            "episode_id": episode,
            "status": "already_staged",
            "speech_requests": 0,
            "duration": json.loads(descriptor[0])["duration"],
        }
    # Lock recording settings for this episode before making any paid request.
    profile = {
        "revision": 1,
        "source": script.sha256,
        "voice": asdict(config.voice),
        "audio": asdict(config.audio),
        "show": asdict(config.show),
        "pronunciation": config.generation.pronunciation_replacements,
        "chunking": [
            config.generation.target_chunk_characters,
            config.generation.max_chunk_characters,
        ],
    }
    profile_bytes = json.dumps(profile, sort_keys=True).encode()
    job = f"{root}/narration/{episode}"
    profile_key = f"{job}/profile.json"
    final_key = f"{job}/finished.mp3"
    final = _find(client, state, final_key)
    pronunciation = config.generation.pronunciation_replacements
    if final is None:
        # Partials and ambiguous requests remain pinned to their original profile.
        _put_once(client, state, profile_key, profile_bytes, "application/json")
    else:
        # A retired provider should not strand valid, fully rendered audio.
        original = _find(client, state, profile_key)
        try:
            prior = json.loads(original[0]) if original is not None else {}
            if (
                not isinstance(prior, dict)
                or type(prior.get("revision")) is not int
                or prior["revision"] != 1
                or prior.get("source") != script.sha256
            ):
                raise ValueError("missing or mismatched profile")
            pronunciation = prior.get("pronunciation")
            if not isinstance(pronunciation, dict) or not all(
                isinstance(key, str) and key and isinstance(value, str)
                for key, value in pronunciation.items()
            ):
                raise ValueError("invalid pronunciation settings")
        except ValueError as exc:
            raise SeriesError(
                "Finished audio cannot be reused: missing or invalid original narration profile."
            ) from exc
    provider = CheckpointSpeech(client, state, job, factory)
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        local = replace(
            config,
            generation=replace(
                config.generation,
                output_directory=folder / "work",
                finished_directory=folder,
                retry_max_attempts=1,
            ),
        )
        audio = folder / f"{episode}.mp3"
        if final is None:
            generate_episode(narration, script.title, local, provider, output_slug=episode)
            _put_once(client, state, final_key, audio.read_bytes(), "audio/mpeg")
        else:
            audio.write_bytes(final[0])
        duration = float(validate_audio(audio)["format"]["duration"])
        audio.with_suffix(".transcript.txt").write_text(
            apply_pronunciation_replacements(narration, pronunciation),
            encoding="utf-8",
        )
        release = datetime.combine(date.fromisoformat(script.date), time(6, 30), EPISODE_TIMEZONE)
        release_list = folder / "releases.toml"
        release_list.write_text(
            f"series = {json.dumps(series)}\n[[episodes]]\nid = {json.dumps(episode)}\n"
            f"title = {json.dumps(script.title, ensure_ascii=False)}\n"
            f"publish_at = {json.dumps(release.isoformat())}\naudio = {json.dumps(audio.name)}\n",
            encoding="utf-8",
        )
        stage_series(release_list, hosting, state, client)
    return {
        "episode_id": episode,
        "status": "staged",
        "speech_requests": provider.requested,
        "reused_chunks": provider.reused,
        "reused_finished": final is not None,
        "duration": round(duration, 3),
    }
