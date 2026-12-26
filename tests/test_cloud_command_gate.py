import sys

import pytest

from commute_podcast.cli import main


@pytest.mark.parametrize(
    "command",
    [
        ["generate", "examples/pilot.md"],
        ["generate-all"],
        ["render-intake", "--episode", "day-001", "--allow-paid-tts"],
        ["publish-series", "--write"],
    ],
)
def test_cloud_transport_cannot_select_an_unguarded_manual_command(monkeypatch, command):
    monkeypatch.setenv("AWS_EXECUTION_ENV", "AWS_ECS_FARGATE")
    monkeypatch.setattr(sys, "argv", ["commute-podcast", "--config", "missing.toml", *command])
    with pytest.raises(SystemExit, match="read-only approved-job commands"):
        main()
