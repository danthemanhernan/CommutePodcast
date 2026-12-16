"""Useful publication failures without SDK messages, request URLs or storage locations."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

from botocore.exceptions import ClientError, EndpointConnectionError, NoCredentialsError

from commute_podcast.series import SeriesError


def series_failure(error: Exception, phase: str) -> str:
    if phase == "state_configuration":
        return "Invalid PODCAST_STATE_S3_URI; use s3://bucket/private-state-prefix."
    if isinstance(error, ClientError):
        # Allowlist every displayed SDK field; even Error.Code is external input.
        operation = error.operation_name
        if operation not in {"ListObjectsV2", "GetObject", "HeadObject", "PutObject"}:
            operation = "request"
        code = error.response.get("Error", {}).get("Code", "")
        hints = {
            "AccessDenied": "Check the role and bucket policies for this S3 operation.",
            "403": "Check the role and bucket policies for this S3 operation.",
            "NoSuchBucket": "Check the bucket in the feed and private-state settings.",
            "NoSuchKey": "A required object is missing; restore the original staged artifact.",
            "404": "A required object is missing; restore the original staged artifact.",
            "NotFound": "A required object is missing; restore the original staged artifact.",
            "PermanentRedirect": "Check AWS_REGION against the bucket region.",
            "AuthorizationHeaderMalformed": "Check AWS_REGION against the bucket region.",
            "ExpiredToken": "The AWS session expired; retry the read-only check.",
            "InvalidToken": "The AWS session is invalid; check the role configuration.",
            "PreconditionFailed": "The object changed concurrently; inspect state before retrying.",
            "412": "The object changed concurrently; inspect state before retrying.",
        }
        hint = hints.get(code, "Check AWS permissions, region and storage configuration.")
        safe_code = code if code in hints else "unrecognized AWS error"
        if code in {"AccessDenied", "403"} and operation == "ListObjectsV2":
            hint = (
                "Cannot list the private series catalog. Check s3:ListBucket on the state bucket "
                "and its s3:prefix condition for STATE-PREFIX/series/SERIES-ID/episodes/."
            )
        return f"S3 {operation} failed ({safe_code}). {hint}"
    if isinstance(error, NoCredentialsError):
        return "AWS credentials are unavailable; check the role-assumption step."
    if isinstance(error, EndpointConnectionError):
        return "Could not reach S3; check AWS_REGION and network connectivity."
    if isinstance(error, ET.ParseError):
        return "The existing feed is not valid XML; inspect it privately before publishing."
    if isinstance(error, json.JSONDecodeError):
        return "A private series descriptor is not valid JSON; restore the catalog record."
    if isinstance(error, SeriesError):
        # SeriesError messages are fixed application strings, never interpolated SDK messages.
        return str(error)
    return (
        "Series operation failed. Check release metadata, existing recordings, "
        "private state configuration and AWS permissions."
    )
