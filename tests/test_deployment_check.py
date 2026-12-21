from io import BytesIO

import pytest
from botocore.exceptions import ClientError

from commute_podcast.deployment_check import check_storage


class Storage:
    def __init__(self, *, allow_outside=False, empty=False, size=3):
        self.allow_outside = allow_outside
        self.empty = empty
        self.size = size
        self.read_arguments = None
        self.body = BytesIO(b"abc" if size else b"")

    def list_objects_v2(self, **arguments):
        assert arguments["MaxKeys"] == 1
        if arguments["Prefix"] == "":
            if not self.allow_outside:
                raise ClientError({"Error": {"Code": "AccessDenied"}}, "ListObjectsV2")
            return {}
        assert arguments["Prefix"] == "private-state/"
        return (
            {}
            if self.empty
            else {"Contents": [{"Key": "private-state/fixture", "Size": self.size}]}
        )

    def get_object(self, **arguments):
        self.read_arguments = arguments
        return {"Body": self.body}


def test_reads_only_a_byte_closes_body_and_requires_outside_denial():
    storage = Storage()
    result = check_storage(storage, "example-private-state", "private-state")
    assert all(result.values())
    assert storage.read_arguments == {
        "Bucket": "example-private-state",
        "Key": "private-state/fixture",
        "Range": "bytes=0-0",
    }
    assert storage.body.closed


def test_empty_object_does_not_request_invalid_range():
    storage = Storage(size=0)
    check_storage(storage, "example-private-state", "private-state")
    assert "Range" not in storage.read_arguments


@pytest.mark.parametrize("options", [{"allow_outside": True}, {"empty": True}])
def test_incomplete_or_overbroad_access_fails_acceptance(options):
    with pytest.raises(ValueError):
        check_storage(Storage(**options), "example-private-state", "private-state")


@pytest.mark.parametrize("prefix", ["", "*", "private/*", "/private", "private/"])
def test_rejects_unbounded_or_ambiguous_prefix(prefix):
    with pytest.raises(ValueError):
        check_storage(Storage(), "example-private-state", prefix)


def test_main_emits_only_sanitized_failure(monkeypatch, capsys, tmp_path):
    import tempfile

    from commute_podcast import deployment_check

    factory = tempfile.TemporaryDirectory
    monkeypatch.setattr(
        deployment_check.tempfile, "TemporaryDirectory", lambda **kwargs: factory(dir=tmp_path)
    )
    monkeypatch.setattr(deployment_check.os, "getuid", lambda: 10001)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("PODCAST_CHECK_BUCKET", "example-private-state")
    monkeypatch.setenv("PODCAST_CHECK_PREFIX", "private-state")

    def fail(*args, **kwargs):
        raise RuntimeError("private-object-key-and-url-must-not-appear")

    monkeypatch.setattr(deployment_check.boto3, "client", fail)
    assert deployment_check.main() == 1
    assert capsys.readouterr().out == '{"acceptance": "failed", "error_type": "RuntimeError"}\n'
