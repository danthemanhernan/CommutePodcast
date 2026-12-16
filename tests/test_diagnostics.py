import json
import xml.etree.ElementTree as ET

import pytest
from botocore.exceptions import ClientError

from commute_podcast.diagnostics import series_failure


@pytest.mark.parametrize(
    "operation,code",
    [
        ("ListObjectsV2", "AccessDenied"),
        ("GetObject", "AccessDenied"),
        ("HeadObject", "404"),
        ("PutObject", "PreconditionFailed"),
        ("ListObjectsV2", "NoSuchBucket"),
        ("GetObject", "PermanentRedirect"),
    ],
)
def test_sdk_diagnostics_preserve_only_safe_fields(operation, code):
    error = ClientError(
        {
            "Error": {"Code": code, "Message": "private-bucket/private-prefix"},
            "ResponseMetadata": {"HTTPHeaders": {"location": "https://private-feed.example"}},
        },
        operation,
    )
    message = series_failure(error, "storage")
    assert operation in message
    assert code in message
    assert "private-bucket" not in message
    assert "private-prefix" not in message
    assert "private-feed" not in message
    if operation == "ListObjectsV2" and code == "AccessDenied":
        assert "s3:ListBucket" in message
        assert "s3:prefix" in message


def test_unknown_sdk_fields_are_not_echoed():
    error = ClientError({"Error": {"Code": "private-token"}}, "private-operation")
    assert "private-token" not in series_failure(error, "storage")
    assert "private-operation" not in series_failure(error, "storage")


def test_configuration_error_names_setting_without_value():
    message = series_failure(ValueError("s3://private-bucket/path"), "state_configuration")
    assert "PODCAST_STATE_S3_URI" in message
    assert "private-bucket" not in message


@pytest.mark.parametrize(
    "error,expected",
    [
        (ET.ParseError("private XML"), "not valid XML"),
        (json.JSONDecodeError("private JSON", "private document", 0), "not valid JSON"),
        (RuntimeError("private exception"), "Series operation failed"),
    ],
)
def test_parsing_and_unknown_failures_are_redacted(error, expected):
    message = series_failure(error, "storage")
    assert expected in message
    assert "private XML" not in message
    assert "private JSON" not in message
    assert "private exception" not in message
