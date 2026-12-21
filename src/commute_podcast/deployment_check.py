"""Finite read-only Fargate acceptance; never narrates or publishes private content."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError


def check_storage(client: Any, bucket: str, prefix: str) -> dict[str, bool]:
    """Read at most one byte in the allowed prefix and confirm outside-list denial."""
    if (
        not prefix
        or prefix.startswith("/")
        or prefix.endswith("/")
        or "*" in prefix
        or "?" in prefix
    ):
        raise ValueError("A literal nonempty private prefix is required")
    listed = client.list_objects_v2(Bucket=bucket, Prefix=f"{prefix}/", MaxKeys=1)
    objects = listed.get("Contents", [])
    if not objects:
        raise ValueError("Acceptance requires an existing object to verify GetObject")
    selected = objects[0]
    if not selected["Key"].startswith(f"{prefix}/"):
        raise ValueError("Unexpected object outside private prefix")
    arguments = {"Bucket": bucket, "Key": selected["Key"]}
    if selected["Size"] > 0:
        arguments["Range"] = "bytes=0-0"
    response = client.get_object(**arguments)
    try:
        content = response["Body"].read(1)
        if selected["Size"] > 0 and len(content) != 1:
            raise ValueError("Expected a readable object byte")
    finally:
        response["Body"].close()
    try:
        client.list_objects_v2(Bucket=bucket, Prefix="", MaxKeys=1)
    except ClientError as error:
        if error.response["Error"]["Code"] != "AccessDenied":
            raise
    else:
        raise ValueError("Task can list outside its approved prefix")
    return {"private_prefix_list": True, "private_object_read": True, "outside_list_denied": True}


def main() -> int:
    try:
        if os.getuid() != 10001:
            raise ValueError("Expected non-root worker identity")
        if os.environ.get("OPENAI_API_KEY"):
            raise ValueError("Acceptance must not receive speech credentials")
        with tempfile.TemporaryDirectory(dir="/work") as folder:
            probe = Path(folder) / "scratch"
            probe.write_bytes(b"ok")
            if probe.read_bytes() != b"ok":
                raise ValueError("Scratch volume verification failed")
        client = boto3.client(
            "s3",
            config=Config(connect_timeout=5, read_timeout=10, retries={"total_max_attempts": 2}),
        )
        result = check_storage(
            client, os.environ["PODCAST_CHECK_BUCKET"], os.environ["PODCAST_CHECK_PREFIX"]
        )
        print(
            json.dumps(
                {"acceptance": "passed", "scratch": True, "speech_requested": False, **result}
            )
        )
        return 0
    except Exception as error:
        # SDK exceptions may include private keys/URLs; emit only the class name.
        print(json.dumps({"acceptance": "failed", "error_type": type(error).__name__}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
