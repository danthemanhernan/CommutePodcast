"""Synthetic authorization values; not a provider price quote or real approval."""

import json
from datetime import UTC, datetime, timedelta

from commute_podcast.speech_controls import LEDGER_KEY, POLICY_KEY


def policy(**changes):
    value = {
        "schema_version": 1,
        "enabled": True,
        "policy_id": "offline-fixture",
        "valid_until": (datetime.now(UTC) + timedelta(days=2)).isoformat(),
        "provider": "openai",
        "model": "gpt-4o-mini-tts",
        "max_request_characters": 10_000,
        "allocation_microusd_per_request": 10_000,
        "job": {
            "requests": 20,
            "characters": 100_000,
            "allocation_microusd": 200_000,
            "max_admission_seconds": 600,
        },
        "daily": {"requests": 40, "characters": 200_000, "allocation_microusd": 400_000},
    }
    value.update(changes)
    return value


def install(client, state, value=None):
    value = value or policy()
    client.objects.setdefault(
        f"{state.prefix}/{LEDGER_KEY}",
        (b'{"schema_version":1,"reservations":{}}', "application/json"),
    )
    client.objects[f"{state.prefix}/{POLICY_KEY}"] = (
        json.dumps(value).encode(),
        "application/json",
    )
    return value
