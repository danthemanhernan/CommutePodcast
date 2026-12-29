"""Exercise the worker image with no network, credentials, or paid speech requests."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def run(
    image: str,
    arguments: list[str],
    *,
    entrypoint: str | None = None,
    mount: Path | None = None,
    success: bool = True,
    image_volume: bool = False,
) -> subprocess.CompletedProcess:
    command = [
        "docker",
        "run",
        "--rm",
        "--network",
        "none",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--pids-limit",
        "128",
        "--tmpfs",
        "/tmp:rw,nosuid,nodev,size=64m,mode=1777",
        "--tmpfs",
        "/work:rw,nosuid,nodev,size=64m,uid=10001,gid=10001,mode=0700",
    ]
    if image_volume:
        # Fargate mounts the image-declared /work volume, rather than Docker tmpfs.
        index = command.index("--tmpfs")
        command = command[:index] + ["--env", "TMPDIR=/work"]
    if mount:
        command += ["--mount", f"type=bind,src={mount},dst=/inputs,readonly"]
    if entrypoint:
        command += ["--entrypoint", entrypoint]
    process = subprocess.run(
        [*command, image, *arguments], capture_output=True, text=True, timeout=120, check=False
    )
    if (process.returncode == 0) != success:
        raise RuntimeError(
            f"Container command returned unexpected status {process.returncode}: "
            f"{process.stderr[-2000:]}"
        )
    return process


PROBE = Path(__file__).with_name("container_probe.py").read_text()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", default="commute-podcast:local-worker")
    args = parser.parse_args()
    result: dict = {"network": "none", "read_only_root": True, "speech_requested": False}
    help_result = run(args.image, ["--help"])
    assert "render-intake" in help_result.stdout
    assert "render-job" in help_result.stdout
    assert "publish-job" in help_result.stdout
    plan = json.loads(run(args.image, ["plan", "/opt/commute/examples/pilot.md"]).stdout)
    assert plan["chunks"] > 0 and plan["words"] > 0
    dry = json.loads(
        run(
            args.image,
            [
                "generate",
                "/opt/commute/examples/pilot.md",
                "--title",
                "Container fixture",
                "--dry-run",
            ],
        ).stdout
    )
    assert dry["dry_run"] is True and dry["job"]["status"] == "completed"
    assert dry["output"] is None
    blocked = run(
        args.image, ["render-intake", "--series", "example", "--episode", "day-001"], success=False
    )
    assert "explicit --allow-paid-tts" in blocked.stderr
    result["paid_render_without_opt_in"] = "blocked"
    result["runtime"] = json.loads(run(args.image, ["-c", PROBE], entrypoint="python").stdout)
    # Exercise installation-specific runtime config and a read-only script mount.
    with TemporaryDirectory(prefix="commute-container-input-") as temporary:
        folder = Path(temporary)
        folder.chmod(0o755)
        config = folder / "podcast.toml"
        config.write_text(
            (ROOT / "container/podcast.toml")
            .read_text()
            .replace('voice = "cedar"', 'voice = "alloy"')
        )
        script = folder / "script.md"
        script.write_text((ROOT / "examples/pilot.md").read_text())
        config.chmod(0o644)
        script.chmod(0o644)
        custom = json.loads(
            run(
                args.image,
                ["--config", "/inputs/podcast.toml", "plan", "/inputs/script.md"],
                mount=folder,
            ).stdout
        )
        assert custom["voice"] == "alloy"
        result["external_config_and_script"] = "passed"
    volume_check = run(
        args.image,
        [
            "-c",
            "import os,tempfile; from pathlib import Path; assert os.getuid()==10001; "
            "p=Path('/work/volume-probe');p.write_text('ok');p.unlink(); "
            "f=tempfile.TemporaryFile();f.write(b'ok');f.close()",
        ],
        entrypoint="python",
        image_volume=True,
    )
    assert volume_check.returncode == 0
    result["image_declared_scratch_volume"] = "passed"
    metadata = json.loads(
        subprocess.check_output(["docker", "image", "inspect", args.image], text=True)
    )[0]
    assert metadata["Config"]["Entrypoint"][:4] == [
        "timeout",
        "--signal=TERM",
        "--kill-after=10s",
        "600s",
    ]
    for code in [
        "import time;time.sleep(5);print('unexpected-completion')",
        "import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);"
        "time.sleep(5);print('unexpected-completion')",
    ]:
        stopped = run(
            args.image,
            ["--signal=TERM", "--kill-after=0.2s", "0.2s", "python", "-c", code],
            entrypoint="timeout",
            success=False,
        )
        assert stopped.returncode in {124, 137}
        assert "unexpected-completion" not in stopped.stdout
    result["process_deadline_and_kill_grace"] = "passed"
    result["plan_chunks"] = plan["chunks"]
    result["dry_run_completed"] = True
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
