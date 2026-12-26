from __future__ import annotations

import json
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import pytest
from botocore.exceptions import ClientError
from speech_fixtures import install, policy
from test_series import STATE, MemoryS3

from commute_podcast.config import load_config
from commute_podcast.intake import CheckpointSpeech
from commute_podcast.speech_controls import (
    LEDGER_KEY,
    SpeechDenied,
    SpeechGuard,
    fingerprint,
)


def guard(client, job="job", **kwargs):
    return SpeechGuard(client, STATE, fingerprint(job), **kwargs)


def reserve(control, request="chunk", characters=10):
    return control.reserve(fingerprint(request), characters, "openai", "gpt-4o-mini-tts")


def ledger(client):
    return json.loads(client.objects[f"{STATE.prefix}/{LEDGER_KEY}"][0])["reservations"]


@pytest.mark.parametrize("case", ["missing", "paused", "expired", "malformed"])
def test_fail_closed_before_factory_or_claim(tmp_path, case):
    client = MemoryS3()
    if case != "missing":
        value = policy()
        if case == "paused":
            value["enabled"] = False
        if case == "expired":
            value["valid_until"] = "2000-01-01T00:00:00+00:00"
        if case == "malformed":
            value["job"]["requests"] = True
        install(client, STATE, value)
    calls = []
    speech = CheckpointSpeech(
        client, STATE, "test/chunks", lambda: calls.append("factory"), guard=guard(client)
    )
    with pytest.raises(SpeechDenied):
        speech.synthesize(
            "A bounded input", tmp_path / "out", load_config(Path("podcast.toml")).voice
        )
    assert calls == [] and client.writes == []


@pytest.mark.parametrize("counter", ["requests", "characters", "allocation_microusd"])
def test_job_caps_survive_clean_worker_and_utc_day_change(counter):
    client = MemoryS3()
    value = policy()
    value["job"][counter] = {"requests": 1, "characters": 15, "allocation_microusd": 15_000}[
        counter
    ]
    install(client, STATE, value)
    now = datetime.now(UTC)
    reserve(guard(client, now=lambda: now), "one")
    with pytest.raises(SpeechDenied, match="allowance exhausted"):
        reserve(guard(client, now=lambda: now + timedelta(days=1)), "two")
    assert len(ledger(client)) == 1


@pytest.mark.parametrize("counter", ["requests", "characters", "allocation_microusd"])
def test_daily_caps_shared_by_different_jobs(counter):
    client = MemoryS3()
    value = policy()
    value["daily"][counter] = {"requests": 1, "characters": 15, "allocation_microusd": 15_000}[
        counter
    ]
    install(client, STATE, value)
    reserve(guard(client, "first"))
    with pytest.raises(SpeechDenied, match="allowance exhausted"):
        reserve(guard(client, "second"))
    assert len(ledger(client)) == 1


def test_daily_rollover_does_not_reset_existing_job_or_old_reservation():
    client = MemoryS3()
    value = policy()
    value["daily"]["requests"] = 1
    install(client, STATE, value)
    now = datetime.now(UTC)
    first = guard(client, "first", now=lambda: now)
    entry = reserve(first)
    assert reserve(guard(client, "first", now=lambda: now)) == entry
    tomorrow = guard(client, "second", now=lambda: now + timedelta(days=1))
    reserve(tomorrow)
    with pytest.raises(SpeechDenied):
        reserve(guard(client, "first", now=lambda: now + timedelta(days=1)))
    assert len(ledger(client)) == 2


def test_pause_and_deadline_rechecked_after_reservation():
    client = MemoryS3()
    value = install(client, STATE)
    ticks = [0]
    control = guard(client, monotonic=lambda: ticks[0])
    entry = reserve(control)
    value["enabled"] = False
    install(client, STATE, value)
    with pytest.raises(SpeechDenied, match="paused"):
        control.confirm(entry, "openai", "gpt-4o-mini-tts")
    value["enabled"] = True
    install(client, STATE, value)
    ticks[0] = 601
    with pytest.raises(SpeechDenied, match="deadline"):
        control.confirm(entry, "openai", "gpt-4o-mini-tts")
    assert len(ledger(client)) == 1


def test_cas_race_reloads_other_workers_reservation():
    client = MemoryS3()
    value = policy()
    value["daily"]["requests"] = 1
    install(client, STATE, value)
    original = client.put_object
    competed = [False]

    def put(**kwargs):
        if kwargs["Key"].endswith(LEDGER_KEY) and not competed[0]:
            competed[0] = True
            reserve(guard(client, "winner"))
        return original(**kwargs)

    client.put_object = put
    with pytest.raises(SpeechDenied, match="allowance exhausted"):
        reserve(guard(client, "loser"))
    assert len(ledger(client)) == 1


def test_uncertain_reservation_write_does_not_create_provider_or_claim(tmp_path):
    client = MemoryS3()
    install(client, STATE)
    original = client.put_object

    def put(**kwargs):
        result = original(**kwargs)
        if kwargs["Key"].endswith(LEDGER_KEY):
            raise TimeoutError("write response lost")
        return result

    client.put_object = put
    calls = []
    speech = CheckpointSpeech(client, STATE, "test", lambda: calls.append(1), guard=guard(client))
    with pytest.raises(SpeechDenied, match="uncertain"):
        speech.synthesize("text", tmp_path / "audio", load_config(Path("podcast.toml")).voice)
    assert (
        not calls
        and len(ledger(client)) == 1
        and not any(k.endswith(".claim") for k in client.objects)
    )
    client.put_object = original
    voice = load_config(Path("podcast.toml")).voice
    request_id = sha256(json.dumps(["text", asdict(voice)], sort_keys=True).encode()).hexdigest()
    assert guard(client).reserve(
        request_id, 4 + len(voice.instructions), voice.provider, voice.model
    )
    assert len(ledger(client)) == 1


def test_changed_price_or_job_caps_cannot_reset_job_counters():
    client = MemoryS3()
    value = install(client, STATE)
    reserve(guard(client), "first")
    value["job"]["requests"] += 1
    install(client, STATE, value)
    with pytest.raises(SpeechDenied):
        reserve(guard(client), "second")
    assert len(ledger(client)) == 1


def test_invalid_ledger_or_inaccessible_storage_fails_closed():
    client = MemoryS3()
    install(client, STATE)
    client.objects[f"{STATE.prefix}/{LEDGER_KEY}"] = (
        b'{"schema_version":1,"reservations":{"bad":{}}}',
        "application/json",
    )
    with pytest.raises(SpeechDenied):
        reserve(guard(client))

    def denied(**kwargs):
        raise ClientError({"Error": {"Code": "AccessDenied"}}, "GetObject")

    client.get_object = denied
    with pytest.raises(SpeechDenied):
        reserve(guard(client))


def test_missing_ledger_never_silently_resets_allowances():
    client = MemoryS3()
    install(client, STATE)
    del client.objects[f"{STATE.prefix}/{LEDGER_KEY}"]
    with pytest.raises(SpeechDenied, match="storage is unavailable"):
        reserve(guard(client))
    assert not client.writes


def test_lowered_daily_cap_is_rechecked_before_dispatch():
    client = MemoryS3()
    value = install(client, STATE)
    control = guard(client)
    entry = reserve(control)
    reserve(guard(client, "other-job"))
    value["daily"]["requests"] = 1
    install(client, STATE, value)
    with pytest.raises(SpeechDenied, match="allowance changed"):
        control.confirm(entry, "openai", "gpt-4o-mini-tts")


def test_slow_control_read_cannot_bypass_the_admission_deadline():
    client = MemoryS3()
    install(client, STATE)
    ticks = [0]
    control = guard(client, monotonic=lambda: ticks[0])
    entry = reserve(control)
    get = client.get_object

    def slow_read(**kwargs):
        result = get(**kwargs)
        if kwargs["Key"].endswith(LEDGER_KEY):
            ticks[0] = 601
        return result

    client.get_object = slow_read
    with pytest.raises(SpeechDenied, match="deadline"):
        control.confirm(entry, "openai", "gpt-4o-mini-tts")
