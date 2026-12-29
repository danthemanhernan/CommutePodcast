from __future__ import annotations

import argparse
import json
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv

from commute_podcast.audio import validate_audio
from commute_podcast.batch import generate_pending_episodes
from commute_podcast.config import ShowConfig, load_config
from commute_podcast.diagnostics import series_failure
from commute_podcast.episode import estimate_minutes, generate_episode
from commute_podcast.feed import build_feed
from commute_podcast.intake import intake_script, next_due, render_intake, verify_private
from commute_podcast.observability import configure_logging, log_event
from commute_podcast.providers import create_speech_provider, speech_chunks
from commute_podcast.publishing import HostingSettings, create_s3_client, publish_feed
from commute_podcast.series import publish_series, stage_series


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="commute-podcast")
    parser.add_argument("--config", type=Path, default=Path("podcast.toml"))
    subparsers = parser.add_subparsers(dest="command", required=True)

    plan = subparsers.add_parser("plan", help="Inspect generation without creating files")
    plan.add_argument("script", type=Path)

    generate = subparsers.add_parser("generate", help="Create an MP3 episode")
    generate.add_argument("script", type=Path)
    generate.add_argument("--title")
    generate.add_argument("--dry-run", action="store_true")

    batch = subparsers.add_parser(
        "generate-all", help="Create every dated transcript not already in the finished folder"
    )
    batch.add_argument("--source-directory", type=Path, default=Path("content/episodes"))
    batch.add_argument("--finished-directory", type=Path, default=Path("episodes/finished"))
    batch.add_argument("--dry-run", action="store_true")
    batch.add_argument(
        "--publish", action="store_true", help="Publish to S3 after a successful batch"
    )
    batch.add_argument("--feed-directory", type=Path, default=Path("episodes/podcast-feed"))

    publish = subparsers.add_parser("publish", help="Build and publish existing finished episodes")
    publish.add_argument("--source-directory", type=Path, default=Path("episodes/finished"))
    publish.add_argument("--feed-directory", type=Path, default=Path("episodes/podcast-feed"))
    publish.add_argument("--dry-run", action="store_true")

    stage = subparsers.add_parser(
        "stage-series", help="Stage existing audio; never generates speech"
    )
    stage.add_argument("--releases", type=Path, default=Path("content/new-series/releases.toml"))
    stage.add_argument("--dry-run", action="store_true")
    series = subparsers.add_parser("publish-series", help="Publish due staged recordings")
    series.add_argument("--series", default="new-series")
    series.add_argument("--write", action="store_true", help="Update RSS; default is read-only")

    intake = subparsers.add_parser("intake-script", help="Archive original Markdown privately")
    intake.add_argument("--series", default="new-series")
    intake.add_argument("script", type=Path)
    render = subparsers.add_parser("render-intake", help="Resume one verified episode")
    render.add_argument("--series", default="new-series")
    select = render.add_mutually_exclusive_group(required=True)
    select.add_argument("--episode")
    select.add_argument("--next-due", action="store_true")
    render.add_argument("--allow-paid-tts", action="store_true")

    feed = subparsers.add_parser("build-feed", help="Prepare existing MP3s for Apple Podcasts")
    feed.add_argument("--source-directory", type=Path, default=Path("episodes/finished"))
    feed.add_argument("--output-directory", type=Path, default=Path("episodes/podcast-feed"))
    feed.add_argument("--description", default="Technical learning for your commute.")

    subparsers.add_parser("check-deployment", help="Run finite read-only deployment acceptance")
    job = subparsers.add_parser(
        "plan-job", help="Validate approved private inputs without speech or publication"
    )
    job.add_argument("--job-key", required=True)
    render_job = subparsers.add_parser(
        "render-job", help="Preflight an approved job; optional guarded private narration"
    )
    render_job.add_argument("--job-key", required=True)
    render_job.add_argument("--allow-paid-tts", action="store_true")

    publication = subparsers.add_parser(
        "publish-job", help="Validate saved audio; optionally publish an isolated acceptance feed"
    )
    publication.add_argument("--job-key", required=True)
    publication.add_argument("--write", action="store_true")

    validate = subparsers.add_parser("validate", help="Validate a generated MP3 with ffprobe")
    validate.add_argument("audio", type=Path)
    return parser


def _hosting_settings() -> HostingSettings:
    try:
        return HostingSettings.parse(
            os.environ.get("PODCAST_BASE_URL", ""), os.environ.get("PODCAST_S3_URI", "")
        )
    except ValueError as error:
        raise SystemExit(str(error)) from None


def _publish(
    source: Path, directory: Path, show: ShowConfig, settings: HostingSettings, *, dry_run: bool
) -> dict:
    try:
        build_feed(
            source,
            directory,
            show,
            base_url=settings.base_url,
            description="Technical learning for your commute.",
        )
        return publish_feed(directory, settings, dry_run=dry_run)
    except (ValueError, RuntimeError, OSError) as error:
        raise SystemExit(str(error)) from None


def main() -> None:
    args = _parser().parse_args()
    if os.environ.get("AWS_EXECUTION_ENV", "").startswith("AWS_ECS") and args.command not in {
        "check-deployment",
        "plan-job",
        "render-job",
        "publish-job",
        "validate",
    }:
        raise SystemExit("Cloud workers accept approved-job commands only.")
    load_dotenv()
    configure_logging()
    if args.command == "check-deployment":
        from commute_podcast.deployment_check import main as check

        raise SystemExit(check())
    if args.command in {"plan-job", "render-job"}:
        from commute_podcast.input_jobs import plan_job, render_job
        from commute_podcast.speech_controls import SpeechDenied

        try:
            state = HostingSettings.parse(
                "https://example.invalid",
                "s3://"
                + os.environ["PODCAST_CHECK_BUCKET"]
                + "/"
                + os.environ["PODCAST_CHECK_PREFIX"],
            )
            operation = plan_job if args.command == "plan-job" else render_job
            result = operation(
                create_s3_client(),
                state,
                args.job_key,
                os.environ["PODCAST_ENGINE_REVISION"],
                os.environ["PODCAST_IMAGE_DIGEST"],
                **({"allow_paid": args.allow_paid_tts} if args.command == "render-job" else {}),
            )
        except SpeechDenied as error:
            print(json.dumps({"status": "blocked", "reason": str(error), "published": False}))
            raise SystemExit(2) from None
        except Exception as error:
            print(json.dumps({"status": "failed", "error_type": type(error).__name__}))
            raise SystemExit(1) from None
        print(json.dumps(result))
        return
    if args.command == "publish-job":
        from commute_podcast.publication_jobs import publish_job

        try:
            source = HostingSettings.parse(
                "https://example.invalid",
                "s3://"
                + os.environ["PODCAST_CHECK_BUCKET"]
                + "/"
                + os.environ["PODCAST_CHECK_PREFIX"],
            )
            hosting = HostingSettings.parse(
                os.environ["PODCAST_PUBLISH_BASE_URL"], os.environ["PODCAST_PUBLISH_S3_URI"]
            )
            result = publish_job(
                create_s3_client(),
                source,
                hosting,
                args.job_key,
                os.environ["PODCAST_ENGINE_REVISION"],
                write=args.write,
            )
        except Exception as error:
            print(json.dumps({"status": "failed", "error_type": type(error).__name__}))
            raise SystemExit(1) from None
        print(json.dumps(result))
        return
    if args.command == "validate":
        print(json.dumps(validate_audio(args.audio), indent=2))
        return
    config = load_config(args.config)
    if args.command in {"intake-script", "render-intake"}:
        from dataclasses import asdict

        if args.command == "render-intake" and not args.allow_paid_tts:
            raise SystemExit("Render requires explicit --allow-paid-tts.")
        phase = "state_configuration"
        try:
            hosting = _hosting_settings()
            state = HostingSettings.parse(
                hosting.base_url, os.environ.get("PODCAST_STATE_S3_URI", "")
            )
            verify_private(hosting, state)
            phase = "storage"
            client = create_s3_client()
            if args.command == "intake-script":
                result = asdict(intake_script(client, state, args.series, args.script))
            else:
                episode = next_due(client, state, args.series) if args.next_due else args.episode
                result = (
                    render_intake(client, hosting, state, args.series, episode, config)
                    if episode
                    else {"status": "no_pending_transcript", "speech_requests": 0}
                )
        except Exception as error:
            raise SystemExit(series_failure(error, phase)) from None
        print(json.dumps(result, indent=2))
        return
    if args.command in {"stage-series", "publish-series"}:
        hosting = _hosting_settings()
        correlation_id = uuid.uuid4().hex
        log_event("series_operation_started", episode_id=correlation_id, phase=args.command)
        failure_phase = "state_configuration"
        try:
            state = HostingSettings.parse(
                hosting.base_url, os.environ.get("PODCAST_STATE_S3_URI", "")
            )
            failure_phase = "storage"
            client = None if args.command == "stage-series" and args.dry_run else create_s3_client()
            if args.command == "stage-series":
                result = stage_series(args.releases, hosting, state, client, dry_run=args.dry_run)
            else:
                result = publish_series(
                    args.series, config.show, hosting, state, client, check=not args.write
                )
        except Exception as error:
            log_event("series_operation_failed", episode_id=correlation_id, phase=args.command)
            # Only allowlisted codes/operations and fixed application text may be displayed.
            raise SystemExit(
                series_failure(error, failure_phase) + " No speech was generated."
            ) from None
        log_event("series_operation_completed", episode_id=correlation_id, phase=args.command)
        print(json.dumps(result, indent=2))
        return
    if args.command == "publish":
        result = _publish(
            args.source_directory,
            args.feed_directory,
            config.show,
            _hosting_settings(),
            dry_run=args.dry_run,
        )
        print(json.dumps(result, indent=2))
        return
    if args.command == "build-feed":
        base_url = os.environ.get("PODCAST_BASE_URL")
        if not base_url:
            raise SystemExit("Set PODCAST_BASE_URL to the HTTPS directory hosting your feed")
        count = build_feed(
            args.source_directory,
            args.output_directory,
            config.show,
            base_url=base_url,
            description=args.description,
        )
        # The base URL may contain a subscriber token: never print it.
        print(json.dumps({"episodes": count, "output_directory": str(args.output_directory)}))
        return
    if args.command == "generate-all":
        # Catch configuration errors before starting paid speech requests.
        hosting = _hosting_settings() if args.publish and not args.dry_run else None
        provider = None if args.dry_run else create_speech_provider(config.voice)
        result = generate_pending_episodes(
            args.source_directory,
            args.finished_directory,
            config,
            provider,
            dry_run=args.dry_run,
        )
        if args.publish:
            if args.dry_run:
                result["publication"] = {"status": "skipped_dry_run"}
            elif not result["failed"] and hosting is not None:
                result["publication"] = _publish(
                    args.finished_directory,
                    args.feed_directory,
                    config.show,
                    hosting,
                    dry_run=False,
                )
            else:
                result["publication"] = {"status": "skipped_generation_failed"}
        print(json.dumps(result, indent=2))
        if result["failed"]:
            raise SystemExit(1)
        return

    script = args.script.read_text(encoding="utf-8").strip()
    if not script:
        raise SystemExit("Script cannot be empty")

    if args.command == "plan":
        chunks = speech_chunks(script, config)
        result = {
            "script": str(args.script),
            "words": len(script.split()),
            "characters": len(script),
            "estimated_minutes": round(estimate_minutes(script), 1),
            "chunks": len(chunks),
            "chunk_characters": [len(chunk) for chunk in chunks],
            "provider": config.voice.provider,
            "model": config.voice.model,
            "voice": config.voice.voice,
        }
    else:
        title = args.title or args.script.stem.replace("-", " ").title()
        provider = None if args.dry_run else create_speech_provider(config.voice)
        result = generate_episode(
            script,
            title,
            config,
            provider,
            dry_run=args.dry_run,
        )

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
