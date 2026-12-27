"""Fail-closed S3 admission controls. Allocations are not provider invoice limits."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from hashlib import sha256
from typing import Any

from botocore.exceptions import ClientError

from commute_podcast.publishing import HostingSettings
from commute_podcast.series import SeriesError

COUNTERS = ("requests", "characters", "allocation_microusd")
POLICY_KEY = "controls/speech-policy.json"
LEDGER_KEY = "controls/speech-ledger.json"
MAX_LEDGER = 8_000_000
HEX = re.compile(r"[0-9a-f]{64}")


class SpeechDenied(SeriesError):
    """Fixed, safe message; no storage identifier, text or credential is interpolated."""


def encode(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def fingerprint(value: Any) -> str:
    return sha256(encode(value)).hexdigest()


def require(ok: bool) -> None:
    if not ok:
        raise SpeechDenied("Speech controls are invalid; no request authorized.")


def positive(value: Any) -> bool:
    return type(value) is int and value > 0


@dataclass(frozen=True)
class Policy:
    value: dict
    binding: str

    @classmethod
    def parse(cls, value: dict, now: datetime) -> Policy:
        require(
            set(value)
            == {
                "schema_version",
                "enabled",
                "policy_id",
                "valid_until",
                "provider",
                "model",
                "max_request_characters",
                "allocation_microusd_per_request",
                "job",
                "daily",
            }
        )
        require(type(value["schema_version"]) is int and value["schema_version"] == 1)
        require(type(value["enabled"]) is bool)
        if not value["enabled"]:
            raise SpeechDenied("Speech is paused; no new request authorized.")
        require(
            all(isinstance(value[k], str) and value[k] for k in ["policy_id", "provider", "model"])
        )
        expiry = datetime.fromisoformat(value["valid_until"].replace("Z", "+00:00"))
        require(expiry.utcoffset() is not None and expiry.utcoffset().total_seconds() == 0)
        if expiry <= now:
            raise SpeechDenied(
                "Speech approval expired; review the policy before requesting audio."
            )
        require(
            positive(value["max_request_characters"])
            and positive(value["allocation_microusd_per_request"])
        )
        require(set(value["job"]) == set(COUNTERS) | {"max_admission_seconds"})
        require(set(value["daily"]) == set(COUNTERS))
        require(all(positive(value[scope][k]) for scope in ["job", "daily"] for k in COUNTERS))
        require(
            positive(value["job"]["max_admission_seconds"])
            and value["job"]["max_admission_seconds"] <= 600
        )
        bound = {
            k: value[k]
            for k in [
                "provider",
                "model",
                "max_request_characters",
                "allocation_microusd_per_request",
                "job",
            ]
        }
        return cls(value, fingerprint(bound))


class SpeechGuard:
    """One conditional-write ledger for a personal installation, shared across workers."""

    def __init__(
        self,
        client: Any,
        state: HostingSettings,
        job_id: str,
        *,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        monotonic: Callable[[], float] = time.monotonic,
    ):
        require(HEX.fullmatch(job_id) is not None)
        self.client, self.state, self.job_id = client, state, job_id
        self.now, self.monotonic = now, monotonic
        self.started = monotonic()

    def _read(self, key: str, limit: int, *, missing: bool = False) -> tuple[dict, str | None]:
        try:
            result = self.client.get_object(
                Bucket=self.state.bucket, Key=f"{self.state.prefix}/{key}"
            )
            try:
                raw = result["Body"].read(limit + 1)
                require(len(raw) <= limit)
                return json.loads(raw), result["ETag"]
            finally:
                result["Body"].close()
        except ClientError:
            raise SpeechDenied(
                "Speech control storage is unavailable; no request authorized."
            ) from None
        except SpeechDenied:
            raise
        except Exception:
            raise SpeechDenied(
                "Speech control storage is invalid; no request authorized."
            ) from None

    def policy(self, provider: str, model: str) -> Policy:
        value, _ = self._read(POLICY_KEY, 16_000)
        try:
            policy = Policy.parse(value, self.now().astimezone(UTC))
        except SpeechDenied:
            raise
        except Exception:
            raise SpeechDenied("Speech controls are invalid; no request authorized.") from None
        require(value["provider"] == provider and value["model"] == model)
        if self.monotonic() - self.started >= value["job"]["max_admission_seconds"]:
            raise SpeechDenied("Speech admission deadline reached; no new request authorized.")
        return policy

    def _entries(self, ledger: dict) -> dict:
        require(
            set(ledger) == {"schema_version", "reservations"}
            and type(ledger["schema_version"]) is int
            and ledger["schema_version"] == 1
        )
        entries = ledger["reservations"]
        require(isinstance(entries, dict))
        try:
            for key, entry in entries.items():
                require(HEX.fullmatch(key) is not None)
                require(
                    set(entry) == {"job", "binding", "day", "characters", "allocation_microusd"}
                )
                require(
                    HEX.fullmatch(entry["job"]) is not None
                    and HEX.fullmatch(entry["binding"]) is not None
                )
                require(date.fromisoformat(entry["day"]).isoformat() == entry["day"])
                require(positive(entry["characters"]) and positive(entry["allocation_microusd"]))
        except SpeechDenied:
            raise
        except Exception:
            raise SpeechDenied(
                "Speech ledger is invalid; reconcile before requesting audio."
            ) from None
        return entries

    def reserve(self, request_id: str, characters: int, provider: str, model: str) -> dict:
        require(HEX.fullmatch(request_id) is not None and positive(characters))
        policy = self.policy(provider, model)
        require(characters <= policy.value["max_request_characters"])
        token = fingerprint([self.job_id, request_id])
        entry = {
            "job": self.job_id,
            "binding": policy.binding,
            "day": self.now().astimezone(UTC).date().isoformat(),
            "characters": characters,
            "allocation_microusd": policy.value["allocation_microusd_per_request"],
        }
        for _ in range(5):
            ledger, etag = self._read(LEDGER_KEY, MAX_LEDGER)
            entries = self._entries(ledger)
            if token in entries:
                require(entries[token] == entry)
                return entry  # Same reservation is reusable, never charged twice in the ledger.
            job = [x for x in entries.values() if x["job"] == self.job_id]
            require(all(x["binding"] == policy.binding for x in job))
            daily = [x for x in entries.values() if x["day"] == entry["day"]]
            for scope, selected in [("job", job), ("daily", daily)]:
                used = {
                    "requests": len(selected),
                    "characters": sum(x["characters"] for x in selected),
                    "allocation_microusd": sum(x["allocation_microusd"] for x in selected),
                }
                addition = {
                    "requests": 1,
                    "characters": characters,
                    "allocation_microusd": entry["allocation_microusd"],
                }
                if any(used[k] + addition[k] > policy.value[scope][k] for k in COUNTERS):
                    raise SpeechDenied("Speech allowance exhausted; no new request authorized.")
            entries[token] = entry
            raw = encode(ledger)
            require(len(raw) <= MAX_LEDGER)
            try:
                self.client.put_object(
                    Bucket=self.state.bucket,
                    Key=f"{self.state.prefix}/{LEDGER_KEY}",
                    Body=raw,
                    ContentType="application/json",
                    CacheControl="no-store",
                    **({"IfMatch": etag} if etag else {"IfNoneMatch": "*"}),
                )
                return entry
            except ClientError as error:
                if error.response["Error"]["Code"] not in {
                    "PreconditionFailed",
                    "412",
                    "ConditionalRequestConflict",
                    "409",
                }:
                    raise SpeechDenied(
                        "Speech reservation failed; no request authorized."
                    ) from None
            except Exception:
                raise SpeechDenied(
                    "Speech reservation is uncertain; no request authorized."
                ) from None
        raise SpeechDenied("Speech ledger changed concurrently; retry validation before audio.")

    def confirm(self, entry: dict, provider: str, model: str) -> None:
        policy = self.policy(provider, model)
        require(entry["binding"] == policy.binding)
        ledger, _ = self._read(LEDGER_KEY, MAX_LEDGER)
        entries = self._entries(ledger)
        require(entry in entries.values())
        for scope, selected in [
            ("job", [x for x in entries.values() if x["job"] == self.job_id]),
            ("daily", [x for x in entries.values() if x["day"] == entry["day"]]),
        ]:
            used = {
                "requests": len(selected),
                "characters": sum(x["characters"] for x in selected),
                "allocation_microusd": sum(x["allocation_microusd"] for x in selected),
            }
            if any(used[k] > policy.value[scope][k] for k in COUNTERS):
                raise SpeechDenied("Speech allowance changed; no new request authorized.")
        # Storage reads may be slow; check clocks again immediately before dispatch.
        Policy.parse(policy.value, self.now().astimezone(UTC))
        if self.monotonic() - self.started >= policy.value["job"]["max_admission_seconds"]:
            raise SpeechDenied("Speech admission deadline reached; no new request authorized.")
        if entry["day"] != self.now().astimezone(UTC).date().isoformat():
            raise SpeechDenied(
                "Speech reservation crossed UTC days; reconcile before requesting audio."
            )
