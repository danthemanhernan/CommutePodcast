from dataclasses import replace
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from commute_podcast.config import VoiceConfig, load_config
from commute_podcast.providers import create_speech_provider, speech_chunks
from commute_podcast.providers.polly import PollyTTSProvider
from commute_podcast.providers.selection import PROVIDERS

VOICE = VoiceConfig("polly", "neural", "Matthew", "mp3", "")


@pytest.mark.parametrize("engine", ["standard", "neural"])
def test_polly_plain_text_stream_closes_and_disables_sdk_retries(monkeypatch, tmp_path, engine):
    constructed, requests, streams = [], [], []

    def synthesize(**kwargs):
        requests.append(kwargs)
        stream = BytesIO(b"mock-audio")
        streams.append(stream)
        return {"AudioStream": stream}

    def client(service, **kwargs):
        constructed.append((service, kwargs["config"]))
        return SimpleNamespace(synthesize_speech=synthesize)

    monkeypatch.setattr("commute_podcast.providers.polly.boto3.client", client)
    voice = replace(VOICE, model=engine)
    provider = create_speech_provider(voice)
    assert not constructed  # Registry selection itself is offline and credential-free.
    for n in range(2):
        provider.synthesize("Technical narration.", tmp_path / f"{n}.mp3", voice)
    assert len(constructed) == 1
    assert constructed[0][0] == "polly"
    config = constructed[0][1]
    assert config.retries == {"total_max_attempts": 1}
    assert config.connect_timeout == 5 and config.read_timeout == 45
    assert (
        requests
        == [
            {
                "Engine": engine,
                "VoiceId": "Matthew",
                "Text": "Technical narration.",
                "TextType": "text",
                "OutputFormat": "mp3",
                "SampleRate": "24000",
            }
        ]
        * 2
    )
    assert all(stream.closed for stream in streams)
    assert (tmp_path / "0.mp3").read_bytes() == b"mock-audio"


@pytest.mark.parametrize(
    "change",
    [
        {"instructions": "Speak dramatically"},
        {"model": "generative"},
        {"format": "wav"},
        {"voice": ""},
    ],
)
def test_polly_rejects_unsupported_settings_before_client_creation(change, monkeypatch, tmp_path):
    monkeypatch.setattr(
        "commute_podcast.providers.polly.boto3.client",
        lambda *a, **k: pytest.fail("Invalid settings reached AWS client creation"),
    )
    with pytest.raises(ValueError):
        PollyTTSProvider().synthesize("test", tmp_path / "no.mp3", replace(VOICE, **change))


def test_polly_stream_failure_closes_and_never_retries(monkeypatch, tmp_path):
    class Broken(BytesIO):
        def read(self, size):
            raise TimeoutError("Simulated stream loss")

    stream = Broken()
    calls = []

    def synthesize(**kwargs):
        calls.append(1)
        return {"AudioStream": stream}

    provider = PollyTTSProvider()
    provider.client = SimpleNamespace(synthesize_speech=synthesize)
    with pytest.raises(TimeoutError):
        provider.synthesize("A test", tmp_path / "partial.mp3", VOICE)
    assert calls == [1] and stream.closed


def test_provider_limit_applies_even_when_configured_chunks_are_larger():
    config = replace(load_config(Path("podcast.toml")), voice=VOICE)
    text = "Sentence of technical narration. " * 400
    chunks = speech_chunks(text, config)
    assert len(chunks) > 1 and max(map(len, chunks)) <= 3000
    assert " ".join(" ".join(chunks).split()) == " ".join(text.split())
    with pytest.raises(ValueError, match="indivisible word"):
        speech_chunks("x" * 3001, config)


@pytest.mark.parametrize("text", ["", "x" * 3001])
def test_provider_rejects_empty_or_oversized_input_without_calling_aws(text, monkeypatch, tmp_path):
    monkeypatch.setattr(
        "commute_podcast.providers.polly.boto3.client",
        lambda *a, **k: pytest.fail("Invalid text reached AWS client creation"),
    )
    with pytest.raises(ValueError):
        PollyTTSProvider().synthesize(text, tmp_path / "no.mp3", VOICE)


def test_another_adapter_can_be_selected_without_changing_orchestration(monkeypatch):
    class ExampleAdapter:
        max_text_characters = 25

        @staticmethod
        def validate_config(config):
            assert config.provider == "example"

        def synthesize(self, text, destination, config):
            pass

    monkeypatch.setitem(PROVIDERS, "example", ExampleAdapter)
    voice = replace(VOICE, provider="example")
    config = replace(load_config(Path("podcast.toml")), voice=voice)
    assert isinstance(create_speech_provider(voice), ExampleAdapter)
    assert max(map(len, speech_chunks("One sentence. Another sentence.", config))) <= 25
    with pytest.raises(ValueError, match="not installed"):
        create_speech_provider(replace(voice, provider="missing"))
