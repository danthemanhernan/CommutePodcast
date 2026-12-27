import json
from pathlib import Path

import pytest
from test_series import STATE, MemoryS3

from commute_podcast.speech_controls import (
    LEDGER_KEY,
    POLICY_KEY,
    SpeechDenied,
    initialize_controls,
)


def disabled():
    return json.loads(Path("examples/controls/speech-policy.disabled.json").read_text())


def test_first_install_is_paused_and_repeat_preserves_existing_ledger():
    client = MemoryS3()
    assert initialize_controls(client, STATE, disabled())["writes"] == 2
    assert json.loads(client.objects[f"state/{POLICY_KEY}"][0])["enabled"] is False
    ledger = {
        "schema_version": 1,
        "reservations": {
            "a" * 64: {
                "job": "b" * 64,
                "binding": "c" * 64,
                "day": "2026-01-01",
                "characters": 123,
                "allocation_microusd": 1000,
            }
        },
    }
    original = json.dumps(ledger).encode()
    client.objects[f"state/{LEDGER_KEY}"] = (original, "application/json")
    writes = list(client.writes)
    assert initialize_controls(client, STATE, disabled())["writes"] == 0
    assert client.writes == writes
    assert client.objects[f"state/{LEDGER_KEY}"][0] == original


@pytest.mark.parametrize("missing", [LEDGER_KEY, POLICY_KEY])
def test_partial_or_deleted_controls_are_never_reset(missing):
    client = MemoryS3()
    initialize_controls(client, STATE, disabled())
    del client.objects[f"state/{missing}"]
    writes = list(client.writes)
    with pytest.raises(SpeechDenied):
        initialize_controls(client, STATE, disabled())
    assert client.writes == writes


def test_initializer_cannot_enable_speech_or_overwrite_policy():
    client = MemoryS3()
    value = disabled()
    value["enabled"] = True
    with pytest.raises(SpeechDenied):
        initialize_controls(client, STATE, value)
    assert not client.writes
    initialize_controls(client, STATE, disabled())
    client.objects[f"state/{POLICY_KEY}"] = (json.dumps(value).encode(), "application/json")
    writes = list(client.writes)
    with pytest.raises(SpeechDenied):
        initialize_controls(client, STATE, disabled())
    assert client.writes == writes
