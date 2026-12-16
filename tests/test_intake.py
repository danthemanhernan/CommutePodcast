import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from test_series import HOST, NOW, STATE, MemoryS3, run

from commute_podcast.config import load_config
from commute_podcast.intake import Script, check_intake, intake_script, next_due, render_intake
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

    def render():
        return render_intake(
            client, HOST, STATE, "new-series", "day-001", config, factory=FakeSpeech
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
    result = render()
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


def test_readback_is_read_only_and_rechecks_original_byte_hash(tmp_path):
    client = MemoryS3()
    receipt = intake_script(client, STATE, "new-series", source(tmp_path))
    writes = len(client.writes)
    recovered, _ = check_intake(client, STATE, "new-series", "day-001")
    assert receipt == recovered and len(client.writes) == writes
    key = f"state/series/new-series/sources/{receipt.sha256}.md"
    data, kind = client.objects[key]
    client.objects[key] = (data + b"altered", kind)
    with pytest.raises(SeriesError, match="metadata or content hash"):
        check_intake(client, STATE, "new-series", "day-001")


def test_scheduler_does_not_narrate_a_later_lesson_across_a_gap(tmp_path):
    client = MemoryS3()
    first = source(tmp_path)
    third = first.with_name("2026-12-13-day-003-workflow-vs-agent.md")
    third.write_bytes(first.read_bytes().replace(b"Day 001", b"Day 003"))
    intake_script(client, STATE, "new-series", third)
    with pytest.raises(SeriesError, match="expected day-001"):
        next_due(client, STATE, "new-series", now=NOW)

    intake_script(client, STATE, "new-series", first)
    assert next_due(client, STATE, "new-series", now=NOW) == "day-001"
    client.objects["state/series/new-series/episodes/day-001.json"] = (b"{}", "application/json")
    with pytest.raises(SeriesError, match="expected day-002"):
        next_due(client, STATE, "new-series", now=NOW)
