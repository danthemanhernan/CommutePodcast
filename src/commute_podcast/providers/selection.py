"""Small explicit adapter registry; orchestration never selects a vendor itself."""

from commute_podcast.chunking import chunk_script
from commute_podcast.config import AppConfig, VoiceConfig

from .base import SpeechProvider
from .openai_tts import OpenAITTSProvider
from .polly import PollyTTSProvider

PROVIDERS = {"openai": OpenAITTSProvider, "polly": PollyTTSProvider}


def validate_voice(config: VoiceConfig):
    try:
        adapter = PROVIDERS[config.provider]
    except KeyError:
        raise ValueError("The selected speech adapter is not installed.") from None
    adapter.validate_config(config)
    return adapter


def create_speech_provider(config: VoiceConfig) -> SpeechProvider:
    return validate_voice(config)()


def speech_chunk_limits(config: AppConfig) -> tuple[int, int]:
    adapter = validate_voice(config.voice)
    maximum = min(config.generation.max_chunk_characters, adapter.max_text_characters)
    return min(config.generation.target_chunk_characters, maximum), maximum


def speech_chunks(text: str, config: AppConfig) -> list[str]:
    target, maximum = speech_chunk_limits(config)
    chunks = chunk_script(text, target=target, maximum=maximum)
    if any(len(chunk) > maximum for chunk in chunks):
        raise ValueError("An indivisible word exceeds the speech adapter input limit.")
    return chunks
