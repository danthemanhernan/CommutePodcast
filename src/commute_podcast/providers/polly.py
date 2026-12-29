"""Plain-text Polly narration; AWS credentials come from the normal SDK chain."""

from __future__ import annotations

import re
from functools import cached_property
from pathlib import Path

import boto3
from botocore.config import Config

from commute_podcast.config import VoiceConfig


class PollyTTSProvider:
    max_text_characters = 3000

    @staticmethod
    def validate_config(config: VoiceConfig) -> None:
        if (
            config.provider != "polly"
            or config.model not in {"standard", "neural"}
            or config.format != "mp3"
            or config.instructions.strip()
            or re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", config.voice) is None
        ):
            raise ValueError(
                "Polly requires standard/neural, an explicit voice, MP3 and empty instructions."
            )

    @cached_property
    def client(self):
        return boto3.client(
            "polly",
            config=Config(connect_timeout=5, read_timeout=45, retries={"total_max_attempts": 1}),
        )

    def synthesize(self, text: str, destination: Path, config: VoiceConfig) -> None:
        self.validate_config(config)
        if not 0 < len(text) <= self.max_text_characters:
            raise ValueError("Polly text must contain 1–3000 characters.")
        response = self.client.synthesize_speech(
            Engine=config.model,
            VoiceId=config.voice,
            Text=text,
            TextType="text",
            OutputFormat="mp3",
            SampleRate="24000",
        )
        stream = response["AudioStream"]
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("wb") as output:
                while block := stream.read(64 * 1024):
                    output.write(block)
        finally:
            stream.close()
