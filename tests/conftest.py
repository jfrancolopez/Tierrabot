import os
import socket
import ssl
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager

import pytest


@contextmanager
def serving(path, mode="simulation", tls=False):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    options = []
    ctx = None
    if tls:
        cert, key = path / "cert.pem", path / "private.key"
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=localhost",
                "-addext",
                "subjectAltName=IP:127.0.0.1",
                "-keyout",
                key,
                "-out",
                cert,
            ],
            check=True,
            capture_output=True,
        )
        options = ["--ssl-keyfile", key, "--ssl-certfile", cert]
        ctx = ssl.create_default_context(cafile=str(cert))
        url = url.replace("http:", "https:")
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
            *options,
        ],
        env=dict(os.environ, ORIGIN=url, DATA=str(path), MODE=mode),
    )
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen(
                    url + "/health", timeout=0.3, context=ctx
                ).close()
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
