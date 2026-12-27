"""Default suite is offline; an environment file cannot opt tests into billing."""

import socket

import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--run-paid",
        action="store_true",
        default=False,
        help="Explicitly allow opt-in paid integration after budget approval",
    )


@pytest.fixture(autouse=True)
def offline_by_default(request, monkeypatch):
    if request.node.get_closest_marker("integration"):
        if not request.config.getoption("--run-paid"):
            pytest.skip("Paid integration requires explicit --run-paid and budget authorization")
        return
    monkeypatch.setenv("PYTHON_DOTENV_DISABLED", "1")
    monkeypatch.delenv("RUN_REAL_API_TESTS", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    def blocked(*args, **kwargs):
        raise RuntimeError("Network disabled in ordinary tests")

    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
