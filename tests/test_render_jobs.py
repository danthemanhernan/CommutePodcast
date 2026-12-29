import copy
import json
import shutil
import subprocess
import sys

import pytest
from speech_fixtures import install, policy
from test_input_jobs import IMAGE, REVISION, prepare_job, submit_job
from test_input_jobs import content as content
from test_series import STATE, MemoryS3

from commute_podcast.cli import main
from commute_podcast.input_jobs import InputError, render_job
from commute_podcast.intake import Script
from commute_podcast.series import SeriesError
from commute_podcast.speech_controls import LEDGER_KEY, POLICY_KEY, SpeechDenied, SpeechGuard


@pytest.fixture
def prepared(content):
    job, script = prepare_job(content, "fixture", "acceptance", IMAGE)
    client = MemoryS3()
    key = submit_job(client, STATE, job, script)
    install(client, STATE)
    return client, key


def forbidden():
    pytest.fail("Preflight constructed a speech provider")


def test_default_preflight_is_read_only_even_with_valid_policy(prepared):
    client, key = prepared
    writes = list(client.writes)
    result = render_job(client, STATE, key, REVISION, IMAGE, factory=forbidden)
    assert result["status"] == "ready" and result["speech_requests"] == 0
    assert result["published"] is False and client.writes == writes
    assert json.loads(client.objects[f"state/{LEDGER_KEY}"][0])["reservations"] == {}


@pytest.mark.parametrize(
    "counter,limit", [("requests", 1), ("characters", 2), ("allocation_microusd", 10_000)]
)
def test_preflight_detects_daily_allowance_used_by_another_job(prepared, counter, limit):
    client, key = prepared
    value = policy()
    value["daily"][counter] = limit
    install(client, STATE, value)
    SpeechGuard(client, STATE, "c" * 64).reserve("d" * 64, 2, "openai", "gpt-4o-mini-tts")
    writes = list(client.writes)
    with pytest.raises(SpeechDenied, match="allowance"):
        render_job(client, STATE, key, REVISION, IMAGE, factory=forbidden)
    assert client.writes == writes


@pytest.mark.parametrize("condition", ["paused", "missing_policy", "missing_ledger", "expired"])
@pytest.mark.parametrize("allow_paid", [False, True])
def test_missing_or_disabled_controls_never_construct_provider(prepared, condition, allow_paid):
    client, key = prepared
    if condition == "missing_policy":
        del client.objects[f"state/{POLICY_KEY}"]
    elif condition == "missing_ledger":
        del client.objects[f"state/{LEDGER_KEY}"]
    else:
        value = (
            policy(enabled=False)
            if condition == "paused"
            else policy(valid_until="1970-01-01T00:00:00Z")
        )
        install(client, STATE, value)
    with pytest.raises(SpeechDenied):
        render_job(client, STATE, key, REVISION, IMAGE, allow_paid=allow_paid, factory=forbidden)
    assert not any(k.endswith(".claim") for k in client.objects)


def test_wrong_release_cannot_reach_rendering(prepared):
    client, key = prepared
    writes = list(client.writes)
    with pytest.raises(InputError):
        render_job(client, STATE, key, "c" * 40, IMAGE, allow_paid=True, factory=forbidden)
    assert client.writes == writes


def test_changed_original_between_validation_and_render_is_rejected(prepared, monkeypatch):
    from dataclasses import asdict

    from commute_podcast.intake import render_intake

    client, key = prepared
    receipt_key = "state/series/acceptance/inbox/day-001.json"

    def changed(*args, **kwargs):
        receipt = json.loads(client.objects[receipt_key][0])
        raw = client.objects[f"state/series/acceptance/sources/{receipt['sha256']}.md"][0]
        record, _ = Script.parse(receipt["filename"], raw.replace(b"fictional", b"changed"))
        client.objects[receipt_key] = (json.dumps(asdict(record)).encode(), "application/json")
        client.objects[f"state/series/acceptance/sources/{record.sha256}.md"] = (
            raw.replace(b"fictional", b"changed"),
            "text/markdown",
        )
        return render_intake(*args, **kwargs)

    monkeypatch.setattr("commute_podcast.input_jobs.render_intake", changed)
    with pytest.raises(SeriesError, match="approved original changed"):
        render_job(client, STATE, key, REVISION, IMAGE, allow_paid=True, factory=forbidden)


def test_fresh_cloud_attempt_does_not_retry_an_uncertain_provider_result(prepared):
    client, key = prepared
    calls = []

    class LostResponse:
        def synthesize(self, text, destination, voice):
            calls.append(1)
            raise TimeoutError("Simulated uncertain response; no network")

    with pytest.raises(TimeoutError):
        render_job(client, STATE, key, REVISION, IMAGE, allow_paid=True, factory=LostResponse)
    ledger = client.objects[f"state/{LEDGER_KEY}"][0]
    fresh = MemoryS3()
    fresh.objects = copy.deepcopy(client.objects)
    with pytest.raises(SeriesError, match="Reconcile"):
        render_job(fresh, STATE, key, REVISION, IMAGE, allow_paid=True, factory=forbidden)
    assert calls == [1] and fresh.objects[f"state/{LEDGER_KEY}"][0] == ledger


def test_ecs_cli_defaults_to_preflight_and_uses_approved_config(prepared, monkeypatch, capsys):
    client, key = prepared
    monkeypatch.setenv("AWS_EXECUTION_ENV", "AWS_ECS_FARGATE")
    monkeypatch.setenv("PODCAST_CHECK_BUCKET", STATE.bucket)
    monkeypatch.setenv("PODCAST_CHECK_PREFIX", STATE.prefix)
    monkeypatch.setenv("PODCAST_ENGINE_REVISION", REVISION)
    monkeypatch.setenv("PODCAST_IMAGE_DIGEST", IMAGE)
    monkeypatch.setattr("commute_podcast.cli.create_s3_client", lambda: client)
    monkeypatch.setattr(
        sys, "argv", ["commute-podcast", "--config", "missing.toml", "render-job", "--job-key", key]
    )
    writes = list(client.writes)
    main()
    assert json.loads(capsys.readouterr().out)["status"] == "ready"
    assert client.writes == writes
    install(client, STATE, policy(enabled=False))
    with pytest.raises(SystemExit) as exit:
        main()
    assert exit.value.code == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "blocked" and "paused" in result["reason"]
    assert "fixture" not in json.dumps(result)


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg")
def test_private_render_and_paused_restart_never_stage_or_publish(prepared, tmp_path):
    client, key = prepared
    audio = tmp_path / "synthetic.mp3"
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
            str(audio),
        ],
        check=True,
    )
    calls = []

    class FakeSpeech:
        def synthesize(self, text, destination, voice):
            calls.append(text)
            destination.write_bytes(audio.read_bytes())

    before = len(client.writes)
    result = render_job(client, STATE, key, REVISION, IMAGE, allow_paid=True, factory=FakeSpeech)
    assert result["status"] == "rendered_private" and result["speech_requests"] == len(calls) == 1
    assert result["published"] is False
    assert all(
        k.startswith("state/series/acceptance/narration/") or k == f"state/{LEDGER_KEY}"
        for k in client.writes[before:]
    )
    assert any(k.endswith("/transcript.txt") for k in client.objects)
    assert not any("/media/" in k or "/episodes/" in k for k in client.writes[before:])
    install(client, STATE, policy(enabled=False))
    fresh = MemoryS3()
    fresh.objects = copy.deepcopy(client.objects)
    result = render_job(fresh, STATE, key, REVISION, IMAGE, allow_paid=True, factory=forbidden)
    assert result["reused_finished"] and result["speech_requests"] == 0 and len(calls) == 1


@pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="FFmpeg")
def test_polly_adapter_uses_the_same_guard_and_private_recovery(prepared, tmp_path, monkeypatch):
    from io import BytesIO
    from pathlib import Path
    from types import SimpleNamespace

    from commute_podcast.input_jobs import canonical
    from commute_podcast.intake import digest

    client, old_key = prepared
    job = json.loads(client.objects[f"state/{old_key}"][0])
    config = Path("examples/podcast.polly.toml").read_text()
    job["inputs"]["config"] = config
    job["identity"]["hashes"]["config"] = digest(config.encode())
    job["job_id"] = digest(canonical(job["identity"]))
    key = f"jobs/{job['job_id']}.json"
    client.objects[f"state/{key}"] = (canonical(job), "application/json")
    value = policy(provider="polly", model="neural")
    install(client, STATE, value)
    audio = tmp_path / "tone.mp3"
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
            str(audio),
        ],
        check=True,
    )
    calls = []

    def synthesize(**kwargs):
        calls.append(kwargs)
        return {"AudioStream": BytesIO(audio.read_bytes())}

    monkeypatch.setattr(
        "commute_podcast.providers.polly.boto3.client",
        lambda *a, **k: SimpleNamespace(synthesize_speech=synthesize),
    )
    result = render_job(client, STATE, key, REVISION, IMAGE)
    assert result["status"] == "ready" and calls == []
    result = render_job(client, STATE, key, REVISION, IMAGE, allow_paid=True)
    assert result["status"] == "rendered_private" and result["speech_requests"] == 1
    assert len(calls) == 1 and calls[0]["Engine"] == "neural"
    install(client, STATE, policy(provider="polly", model="neural", enabled=False))
    fresh = MemoryS3()
    fresh.objects = copy.deepcopy(client.objects)
    result = render_job(fresh, STATE, key, REVISION, IMAGE, allow_paid=True)
    assert result["reused_finished"] and result["speech_requests"] == 0 and len(calls) == 1


def test_whole_episode_too_large_is_rejected_before_first_paid_request(prepared):
    client, key = prepared
    value = policy()
    value["job"]["characters"] = 1
    install(client, STATE, value)
    with pytest.raises(SpeechDenied, match="Episode exceeds"):
        render_job(client, STATE, key, REVISION, IMAGE, allow_paid=True, factory=forbidden)
    assert not any(k.endswith(".claim") for k in client.objects)
    assert json.loads(client.objects[f"state/{LEDGER_KEY}"][0])["reservations"] == {}
