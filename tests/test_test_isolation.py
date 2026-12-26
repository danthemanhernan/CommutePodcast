"""Regression for an env-only opt-in accidentally activating a billed test."""

import os
import subprocess
import sys


def test_environment_opt_in_alone_cannot_enable_paid_integration():
    env = dict(os.environ, RUN_REAL_API_TESTS="1", OPENAI_API_KEY="not-a-real-key")
    env.pop("PYTEST_ADDOPTS", None)
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests/test_integration.py", "-q"],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0
    assert "1 skipped" in result.stdout
