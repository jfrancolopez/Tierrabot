import base64
import gzip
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


artifacts = Path(".local/m27") / (
    "before" if os.getenv("TIERRA_BASELINE") == "1" else "after"
)
results = []
shots = {}
metrics = []


def measure(engine, label, started):
    metrics.append((engine, label, round((time.monotonic() - started) * 1000)))


def capture(page, name):
    if os.getenv("TIERRA_QA") == "1":
        artifacts.mkdir(parents=True, exist_ok=True)
        shots[name] = (
            page.viewport_size,
            page.screenshot(path=artifacts / (name + ".jpg"), type="jpeg", quality=65),
        )


def pytest_runtest_logreport(report):
    if report.when == "call" or report.outcome != "passed":
        results.append((report.nodeid, report.outcome, report.duration))


def pytest_sessionfinish(session, exitstatus):
    if os.getenv("TIERRA_QA") != "1":
        return
    artifacts.mkdir(parents=True, exist_ok=True)
    text = """<!doctype html><meta charset=utf-8><meta name="viewport" content="width=device-width, initial-scale=1"><title>TierraBot QA</title>
<style>body{background:#12212a;color:#eff;font:16px system-ui;margin:4%}td{padding:.3em}.passed{color:#68efbb}.failed{color:#ff8888}img{max-width:100%;max-height:680px}figure{display:inline-grid;gap:1em;margin:10px}</style>
<h1>TierraBot · synthetic operator validation</h1>"""
    text += f"<p>Exit {exitstatus} · {sum(r[1] == 'passed' for r in results)} passed · {sum(r[1] == 'failed' for r in results)} failed · {sum(r[1] == 'skipped' for r in results)} skipped. Application tests only. Durations exclude fixture setup.</p>"
    text += """<style>body{overflow-wrap:anywhere}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr))}figure{min-width:0}table{table-layout:fixed;width:100%}td:first-child{width:60%}summary{cursor:pointer;padding:1em}</style>
    <p>Desktop engines with emulated viewports. Timing includes automation and rendering on loopback. Physical touch, safe areas, Wi-Fi and screen locking need device checks. No hardware readings.</p>
    <details><summary>Application test results</summary><table>"""
    for name, outcome, t in results:
        text += f"<tr><td>{html.escape(name)}</td><td class={outcome}>{outcome}</td><td>{t:.2f} s</td></tr>"
    text += "</table></details><h2>Performance</h2>"
    for ext in ("js", "css"):
        for path in Path("apps/web/dist/assets").glob(f"index-*.{ext}"):
            text += f"<p>Drive {ext} gzip: {len(gzip.compress(path.read_bytes())):,} bytes</p>"
    for engine, label, ms in metrics:
        text += f"<div>{engine} · {label}: {ms} ms</div>"
    text += "<h2>Operator gallery</h2>"
    for name, (size, raw) in shots.items():
        text += f"<h3>{html.escape(name)} · {size['width']} × {size['height']}</h3><section>"
        old = artifacts.parent / "before" / (name + ".jpg")
        images = [("Current", raw)]
        if artifacts.name == "after" and old.is_file() and not old.is_symlink():
            images.insert(0, ("M2.6", old.read_bytes()))
        for label, data in images:
            text += f'<figure><figcaption>{label}</figcaption><img alt="{label} {html.escape(name)}" loading="lazy" src="data:image/jpeg;base64,{base64.b64encode(data).decode()}"></figure>'
        text += "</section>"
    out = artifacts if artifacts.name == "before" else artifacts.parent
    (out / "report.html").write_text(text)
