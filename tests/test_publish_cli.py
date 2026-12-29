import json
import sys
from pathlib import Path

import pytest

from commute_podcast import cli


def configure(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["commute-podcast", *args])
    monkeypatch.setenv("PODCAST_BASE_URL", "https://example.com/private")
    monkeypatch.setenv("PODCAST_S3_URI", "s3://test-bucket/private")
    monkeypatch.setattr(cli, "load_dotenv", lambda: None)


@pytest.mark.parametrize("failed", [True, False])
def test_batch_publication_requires_success(monkeypatch, capsys, failed):
    configure(monkeypatch, "generate-all", "--publish", "--finished-directory", "custom-finished")
    monkeypatch.setattr(cli, "create_speech_provider", lambda voice: object())
    monkeypatch.setattr(
        cli,
        "generate_pending_episodes",
        lambda *a, **k: {
            "failed": [{"error": "failed"}] if failed else [],
            "created": [],
        },
    )
    calls = []
    monkeypatch.setattr(cli, "_publish", lambda *a, **k: calls.append(a) or {"uploaded": 1})
    if failed:
        with pytest.raises(SystemExit) as error:
            cli.main()
        assert error.value.code == 1
        assert not calls
    else:
        cli.main()
        assert calls[0][0] == Path("custom-finished")
    assert "publication" in json.loads(capsys.readouterr().out)


def test_batch_dry_run_never_publishes_or_constructs_provider(monkeypatch, capsys):
    configure(monkeypatch, "generate-all", "--publish", "--dry-run")
    monkeypatch.delenv("PODCAST_S3_URI")
    monkeypatch.setattr(cli, "_publish", lambda *a, **k: pytest.fail("Published in dry run"))
    monkeypatch.setattr(
        cli, "create_speech_provider", lambda voice: pytest.fail("Provider in dry run")
    )
    monkeypatch.setattr(cli, "generate_pending_episodes", lambda *a, **k: {"failed": []})
    cli.main()
    assert json.loads(capsys.readouterr().out)["publication"]["status"] == "skipped_dry_run"


def test_invalid_hosting_fails_before_paid_generation(monkeypatch):
    configure(monkeypatch, "generate-all", "--publish")
    monkeypatch.delenv("PODCAST_S3_URI")
    monkeypatch.setattr(
        cli, "create_speech_provider", lambda voice: pytest.fail("Paid work before validation")
    )
    with pytest.raises(SystemExit, match="PODCAST_S3_URI"):
        cli.main()


def test_publish_only_never_constructs_provider(monkeypatch, capsys):
    configure(monkeypatch, "publish", "--dry-run")
    monkeypatch.setattr(
        cli, "create_speech_provider", lambda voice: pytest.fail("Provider in publish-only")
    )
    monkeypatch.setattr(cli, "build_feed", lambda *a, **k: None)
    monkeypatch.setattr(cli, "publish_feed", lambda *a, **k: {"dry_run": k["dry_run"]})
    cli.main()
    assert json.loads(capsys.readouterr().out) == {"dry_run": True}


@pytest.mark.parametrize("write", [False, True])
def test_series_never_constructs_speech_provider(monkeypatch, capsys, write):
    configure(monkeypatch, "publish-series", *(["--write"] if write else []))
    monkeypatch.setenv("PODCAST_STATE_S3_URI", "s3://test-bucket/state")
    monkeypatch.setattr(
        cli, "create_speech_provider", lambda voice: pytest.fail("Speech during publication")
    )
    monkeypatch.setattr(cli, "create_s3_client", lambda: object())
    calls = []
    monkeypatch.setattr(
        cli, "publish_series", lambda *a, **k: calls.append(k) or {"check": k["check"]}
    )
    cli.main()
    assert calls == [{"check": not write}]
    assert json.loads(capsys.readouterr().out) == {"check": not write}


def test_series_error_does_not_expose_private_details(monkeypatch, capsys):
    configure(monkeypatch, "publish-series")
    monkeypatch.setenv("PODCAST_STATE_S3_URI", "s3://test-bucket/state")

    def fail():
        raise RuntimeError("https://private-token.example.com/secret-prefix")

    monkeypatch.setattr(cli, "create_s3_client", fail)
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert "private-token" not in str(error.value)
    assert "secret-prefix" not in capsys.readouterr().err


def test_series_cli_exposes_safe_s3_failure(monkeypatch, capsys):
    from botocore.exceptions import ClientError

    configure(monkeypatch, "publish-series")
    monkeypatch.setenv("PODCAST_STATE_S3_URI", "s3://test-bucket/state")
    monkeypatch.setattr(cli, "create_s3_client", lambda: object())

    def fail(*args, **kwargs):
        raise ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "private-bucket/subscriber-token"}},
            "ListObjectsV2",
        )

    monkeypatch.setattr(cli, "publish_series", fail)
    with pytest.raises(SystemExit) as error:
        cli.main()
    message = str(error.value)
    assert "ListObjectsV2" in message
    assert "AccessDenied" in message
    assert "No speech was generated" in message
    assert "subscriber-token" not in message + capsys.readouterr().err
