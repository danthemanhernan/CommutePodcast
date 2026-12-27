"""No network: synthesized tones stand in for billed audio at crash boundaries."""

from __future__ import annotations

import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from speech_fixtures import install
from test_series import HOST, STATE, MemoryS3, run

from commute_podcast.config import load_config
from commute_podcast.intake import CheckpointSpeech, intake_script, render_intake
from commute_podcast.series import SeriesError
from commute_podcast.speech_controls import LEDGER_KEY, SpeechGuard, fingerprint

pytestmark = pytest.mark.skipif(
    not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg"
)


@pytest.fixture
def prepared(tmp_path):
    config = load_config(Path("podcast.toml"))
    path = tmp_path / "2026-12-11-day-001-offline-recovery.md"
    path.write_text(
        "# Day 001: Offline recovery\n\n## Narration\n\n"
        "A short fictional recovery fixture.\n\n## Show notes\n\nSynthetic only.\n"
    )
    client = MemoryS3()
    install(client, STATE)
    intake_script(client, STATE, "new-series", path)
    tone = tmp_path / "tone.mp3"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440",
            "-t",
            "0.3",
            str(tone),
        ],
        check=True,
    )
    return client, config, tone


@pytest.mark.parametrize(
    "failure", ["response_lost", "invalid_audio", "before_checkpoint", "after_checkpoint"]
)
def test_restart_never_rebills_missing_results_and_reuses_saved_audio(prepared, failure):
    client, config, tone = prepared
    calls = []

    class Speech:
        def synthesize(self, text, destination, voice):
            calls.append(1)
            if failure == "response_lost":
                raise TimeoutError("simulated billed response loss")
            destination.write_bytes(b"invalid" if failure == "invalid_audio" else tone.read_bytes())

    original = client.put_object

    def put(**kwargs):
        if kwargs["Key"].endswith(".audio") and failure == "before_checkpoint":
            raise OSError("simulated failure before durable checkpoint")
        result = original(**kwargs)
        if kwargs["Key"].endswith(".audio") and failure == "after_checkpoint":
            raise OSError("simulated lost checkpoint response")
        return result

    client.put_object = put
    with pytest.raises((TimeoutError, OSError, ValueError, subprocess.CalledProcessError)):
        render_intake(client, HOST, STATE, "new-series", "day-001", config, factory=Speech)
    assert len(calls) == 1
    # New client/process-local objects see only the durable store, not old scratch.
    fresh = MemoryS3()
    fresh.objects = copy.deepcopy(client.objects)
    if failure == "after_checkpoint":
        result = render_intake(fresh, HOST, STATE, "new-series", "day-001", config, factory=Speech)
        assert result["speech_requests"] == 0 and result["reused_chunks"] == 1
    else:
        with pytest.raises(SeriesError, match="Reconcile"):
            render_intake(fresh, HOST, STATE, "new-series", "day-001", config, factory=Speech)
    assert len(calls) == 1
    reservations = json.loads(fresh.objects[f"{STATE.prefix}/{LEDGER_KEY}"][0])["reservations"]
    assert len(reservations) == 1  # Failed/ambiguous allocations are retained, not refunded.


def test_saved_finished_audio_survives_publish_failure_even_when_speech_is_paused(prepared):
    client, config, tone = prepared
    calls = []

    class Speech:
        def synthesize(self, text, destination, voice):
            calls.append(1)
            destination.write_bytes(tone.read_bytes())

    render_intake(client, HOST, STATE, "new-series", "day-001", config, factory=Speech)
    client.fail_feed = True
    with pytest.raises(RuntimeError):
        run(client, check=False)
    policy = install(client, STATE)
    policy["enabled"] = False
    install(client, STATE, policy)
    result = render_intake(client, HOST, STATE, "new-series", "day-001", config, factory=Speech)
    assert result["status"] == "already_staged" and result["speech_requests"] == 0
    client.fail_feed = False
    assert run(client, check=False)["updated"]
    assert len(calls) == 1


def test_corrupt_saved_chunk_stops_before_new_provider_construction(prepared, tmp_path):
    client, config, _ = prepared
    speech = CheckpointSpeech(
        client,
        STATE,
        "fixture",
        lambda: pytest.fail("must not create provider"),
        guard=SpeechGuard(client, STATE, fingerprint("job")),
    )
    import hashlib
    from dataclasses import asdict

    key = hashlib.sha256(
        json.dumps(["text", asdict(config.voice)], sort_keys=True).encode()
    ).hexdigest()
    client.objects[f"{STATE.prefix}/fixture/chunks/{key}.audio"] = (
        b"invalid",
        "application/octet-stream",
    )
    writes_before = list(client.writes)
    with pytest.raises((ValueError, subprocess.CalledProcessError)):
        speech.synthesize("text", tmp_path / "out.mp3", config.voice)
    assert json.loads(client.objects[f"{STATE.prefix}/{LEDGER_KEY}"][0])["reservations"] == {}
    assert client.writes == writes_before
