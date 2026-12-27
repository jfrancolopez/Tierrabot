import base64
import html
import os
import socket
import ssl
import subprocess
import sys
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path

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


artifacts = Path(".local/m26")
results = []
shots = {}


def capture(page, name):
    if os.getenv("TIERRA_QA") == "1":
        artifacts.mkdir(parents=True, exist_ok=True)
        shots[name] = page.screenshot(
            path=artifacts / (name + ".jpg"), type="jpeg", quality=65
        )


def pytest_runtest_logreport(report):
    if report.when == "call" or report.outcome != "passed":
        results.append((report.nodeid, report.outcome, report.duration))


def pytest_sessionfinish(session, exitstatus):
    if os.getenv("TIERRA_QA") != "1":
        return
    artifacts.mkdir(parents=True, exist_ok=True)
    text = """<!doctype html><meta charset=utf-8><title>TierraBot QA</title>
<style>body{background:#12212a;color:#eff;font:16px system-ui;margin:4%}td{padding:.3em}.passed{color:#68efbb}.failed{color:#ff8888}img{max-width:100%;max-height:680px}figure{display:inline-grid;gap:1em;margin:10px}</style>
<h1>TierraBot · synthetic operator validation</h1>"""
    text += f"<p>Exit {exitstatus} · {sum(r[1] == 'passed' for r in results)} passed · {sum(r[1] == 'failed' for r in results)} failed · {sum(r[1] == 'skipped' for r in results)} skipped. Durations exclude fixture setup.</p><table>"
    for name, outcome, t in results:
        text += f"<tr><td>{html.escape(name)}</td><td class={outcome}>{outcome}</td><td>{t:.2f} s</td></tr>"
    text += "</table>"
    for name, raw in shots.items():
        text += f'<figure><figcaption>{html.escape(name)}</figcaption><img loading="lazy" src="data:image/jpeg;base64,{base64.b64encode(raw).decode()}"></figure>'
    (artifacts / "report.html").write_text(text)
