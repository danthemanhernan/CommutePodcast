import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest
from test_series import HOST, STATE, MemoryS3, run

from commute_podcast.config import load_config
from commute_podcast.intake import Script, intake_script, render_intake
from commute_podcast.series import SeriesError


def source(tmp_path):
    path = tmp_path / "2026-12-11-day-001-agent-anatomy.md"
    path.write_text(
        "# The Engineering Commute — Day 001: Agent Anatomy\n\n## Narration\n\n"
        + ("This episode explains how an agent handles tools safely. " * 110)
        + "\n\n## Show notes\n\nDo not speak this marker or https://example.invalid\n",
        encoding="utf-8",
    )
    return path


def test_intake_stores_exact_source_and_rejects_episode_id_conflict(tmp_path):
    client = MemoryS3()
    path = source(tmp_path)
    record = intake_script(client, STATE, "new-series", path)
    assert client.objects[f"state/series/new-series/sources/{record.sha256}.md"][0] == (
        path.read_bytes()
    )
    writes = len(client.writes)
    assert intake_script(client, STATE, "new-series", path) == record
    assert len(client.writes) == writes
    path.write_bytes(path.read_bytes() + b"edited")
    with pytest.raises(SeriesError, match="Immutable episode conflict"):
        intake_script(client, STATE, "new-series", path)


def test_input_validation(tmp_path):
    path = source(tmp_path)
    record, narration = Script.parse(path.name, path.read_bytes())
    assert (record.episode_id, record.date) == ("day-001", "2026-12-11")
    assert "https://example.invalid" not in narration
    with pytest.raises(SeriesError, match="matching title"):
        Script.parse(path.name.replace("001", "002"), path.read_bytes())


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg")
def test_fresh_runner_reuses_chunk_and_finished_mp3_and_preserves_legacy_rss(tmp_path, monkeypatch):
    # Real FFmpeg/ffprobe, simulated billed speech, existing S3 publisher entry points.
    client = MemoryS3()
    path = source(tmp_path)
    intake_script(client, STATE, "new-series", path)
    calls = []
    config = load_config(Path("podcast.toml"))
    config = replace(
        config,
        generation=replace(
            config.generation, pronunciation_replacements={"episode": "originalmarker"}
        ),
    )
    tone = tmp_path / "fixture"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440",
            "-t",
            "0.3",
            "-f",
            config.voice.format,
            str(tone),
        ],
        check=True,
    )

    class FakeSpeech:
        def synthesize(self, text, destination, config):
            calls.append(text)
            assert "Do not speak" not in text
            destination.write_bytes(tone.read_bytes())

    def render(settings=config):
        return render_intake(
            client, HOST, STATE, "new-series", "day-001", settings, factory=FakeSpeech
        )

    orig = client.put_object

    def interrupted(**kwargs):
        if kwargs["Key"].endswith(".claim") and len(calls) == 1:
            raise OSError("simulated crash before next request")
        return orig(**kwargs)

    monkeypatch.setattr(client, "put_object", interrupted)
    with pytest.raises(OSError):
        render()
    assert len(calls) == 1
    new_config = replace(
        config,
        voice=replace(config.voice, model="replacement-provider-model"),
        generation=replace(
            config.generation,
            pronunciation_replacements={"episode": "NEW-SETTINGS-MARKER"},
        ),
    )
    with pytest.raises(SeriesError, match="Immutable episode conflict"):
        render(new_config)
    assert len(calls) == 1

    def fail_stage(**kwargs):
        if kwargs["Key"].endswith("/episodes/day-001.json"):
            raise OSError("simulated catalog write failure")
        return orig(**kwargs)

    monkeypatch.setattr(client, "put_object", fail_stage)
    with pytest.raises(OSError):
        render()
    assert len(calls) > 1
    assert len(calls) == len(set(calls))
    before = len(calls)
    monkeypatch.setattr(client, "put_object", orig)
    profile_key = "state/series/new-series/narration/day-001/profile.json"
    old_profile = client.objects.pop(profile_key)
    with pytest.raises(SeriesError, match="invalid original narration profile"):
        render(new_config)
    profile = json.loads(old_profile[0])
    profile["source"] = "0" * 64
    client.objects[profile_key] = (json.dumps(profile).encode(), old_profile[1])
    with pytest.raises(SeriesError, match="invalid original narration profile"):
        render(new_config)
    assert len(calls) == before
    client.objects[profile_key] = old_profile

    result = render(new_config)
    assert client.objects[profile_key] == old_profile
    transcripts = [
        data for key, (data, _) in client.objects.items() if "/media/transcripts/" in key
    ]
    assert len(transcripts) == 1
    assert b"originalmarker" in transcripts[0]
    assert b"NEW-SETTINGS-MARKER" not in transcripts[0]
    assert result["reused_finished"] and result["speech_requests"] == 0
    assert result["duration"] > 0 and len(calls) == before
    assert render()["status"] == "already_staged"
    assert len(calls) == before

    client.objects["private/feed.xml"] = (
        b'<rss version="2.0"><channel><title>Original channel</title><item>'
        b"<guid>original-guid</guid><title>Legacy episode</title>"
        b"<description>Original notes</description></item></channel></rss>",
        "application/rss+xml",
    )
    assert run(client, check=False)["updated"]
    first = client.objects["private/feed.xml"][0]
    assert not run(client, check=False)["updated"]
    assert client.objects["private/feed.xml"][0] == first
    rs = ET.fromstring(first)
    assert rs.findtext("channel/title") == "Original channel"
    assert len(rs.findall("channel/item")) == 2
    assert "original-guid" in [node.text for node in rs.findall("channel/item/guid")]
    assert len([node for node in rs.findall("channel/item/title") if "Day 001" in node.text]) == 1
    assert rs.findall("channel/item")[-1].findtext("description") == "Original notes"


def test_ambiguous_speech_failure_does_not_retry(tmp_path):
    client = MemoryS3()
    intake_script(client, STATE, "new-series", source(tmp_path))
    attempts = []

    class UnknownCharge:
        def synthesize(self, text, destination, config):
            attempts.append(1)
            raise TimeoutError("response was lost")

    def render():
        render_intake(
            client,
            HOST,
            STATE,
            "new-series",
            "day-001",
            load_config(Path("podcast.toml")),
            factory=UnknownCharge,
        )

    with pytest.raises(TimeoutError):
        render()
    with pytest.raises(SeriesError, match="may already have been charged"):
        render()
    assert attempts == [1]
