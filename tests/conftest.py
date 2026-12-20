import os, socket, subprocess, sys, time, urllib.request
from contextlib import contextmanager
import pytest


@contextmanager
def serving(path, mode="simulation"):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "apps.server.main:app",
            "--port",
            str(port),
            "--ws-max-size",
            "32768",
        ],
        env=dict(os.environ, ORIGIN=url, DATA=str(path), MODE=mode),
    )
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(url + "/health", timeout=0.3).close()
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise RuntimeError("startup failed")
        yield url, (path / "operator").read_text().strip()
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.fixture
def server(tmp_path):
    with serving(tmp_path) as server:
        yield server
