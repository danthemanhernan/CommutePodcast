"""Executed only inside the offline worker-image smoke check."""

import json
import os
import subprocess
import tempfile
from pathlib import Path

from commute_podcast.audio import combine_audio, validate_audio
from commute_podcast.publishing import HostingSettings
from commute_podcast.series import stage_series

assert os.getuid() == 10001
assert os.environ.get("PYTHON_DOTENV_DISABLED") == "1"
assert not any(
    os.environ.get(k) for k in ["OPENAI_API_KEY", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"]
)
assert not Path("/build").exists()
assert not Path("/opt/commute/.env").exists()
assert not Path("/work/.git").exists()
try:
    assert not Path("/root/.aws").exists()
except PermissionError:
    pass  # A non-root worker must not read the root account home.
assert not Path("/opt/venv/bin/uv").exists()
assert not Path("/opt/venv/bin/pytest").exists()
try:
    Path("/opt/commute/unexpected-write").write_text("blocked")
    raise AssertionError("Root filesystem was writable")
except OSError:
    pass
with tempfile.TemporaryDirectory(dir="/work") as temporary:
    folder = Path(temporary)
    part = folder / "part.mp3"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=24000",
            "-t",
            "0.4",
            str(part),
        ],
        check=True,
    )
    final = folder / "combined.mp3"
    combine_audio([part, part], final, normalize=True, loudness_lufs=-16)
    metadata = validate_audio(final)
    duration = float(metadata["format"]["duration"])
    assert 0.7 < duration < 2
    final.with_suffix(".transcript.txt").write_text("Synthetic offline audio fixture.")
    release = folder / "releases.toml"
    release.write_text(
        'series = "offline-fixture"\n[[episodes]]\nid = "sample-001"\n'
        'title = "Synthetic offline fixture"\n'
        'publish_at = "2026-01-01T00:00:00+00:00"\naudio = "combined.mp3"\n'
    )
    hosting = HostingSettings.parse("https://example.invalid/feed", "s3://example-podcast/delivery")
    state = HostingSettings.parse(hosting.base_url, "s3://example-podcast/private-state")
    staged = stage_series(release, hosting, state, None, dry_run=True)
    assert staged == {"validated": 1, "staged": 0}
print(
    json.dumps(
        {
            "uid": os.getuid(),
            "synthetic_audio_seconds": round(duration, 3),
            "stage_dry_run": staged,
            "runtime_without_build_tools": True,
        }
    )
)
