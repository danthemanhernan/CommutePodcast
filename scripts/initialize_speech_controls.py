"""One-time operator setup. Never run to repair/reset a missing ledger."""

import argparse
import json
import os
from pathlib import Path

from commute_podcast.publishing import HostingSettings, create_s3_client
from commute_podcast.speech_controls import initialize_controls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-install", action="store_true", required=True)
    parser.add_argument(
        "--policy", type=Path, default=Path("examples/controls/speech-policy.disabled.json")
    )
    args = parser.parse_args()
    try:
        state = HostingSettings.parse(
            "https://example.invalid",
            "s3://" + os.environ["PODCAST_CHECK_BUCKET"] + "/" + os.environ["PODCAST_CHECK_PREFIX"],
        )
        policy = json.loads(args.policy.read_bytes())
        print(json.dumps(initialize_controls(create_s3_client(), state, policy)))
    except Exception as error:
        raise SystemExit("Control initialization stopped: " + type(error).__name__) from None


if __name__ == "__main__":
    main()
