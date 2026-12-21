"""Inspect dependencies and effective Compose settings. No writes or daemon start."""

import json
import os
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlsplit


def check(label, ok):
    print(("OK    " if ok else "CHECK ") + label)
    return ok


for tool in [
    "python3",
    "make",
    "git",
    "docker",
    "uv",
    "node",
    "npm",
    "g++",
    "openssl",
    "pio",
    "sqlite3",
    "curl",
    "flock",
]:
    check(tool, shutil.which(tool))
if shutil.which("node"):
    ver = subprocess.check_output(["node", "-v"], text=True).strip()
    check(
        f"Node {ver} (use 22.12+ or 24)",
        tuple(map(int, ver[1:].split(".")[:2])) >= (22, 12),
    )
if shutil.which("docker"):
    context = subprocess.run(
        ["docker", "context", "show"], capture_output=True, text=True
    )
    check(
        "Docker default local context (verify any override)",
        context.stdout.strip() == "default" and not os.getenv("DOCKER_HOST"),
    )
    check(
        "System socket readable/writable (group refresh may be needed)",
        os.access("/var/run/docker.sock", os.R_OK | os.W_OK),
    )
    conf = subprocess.run(
        ["docker", "compose", "config", "--format", "json"],
        capture_output=True,
        text=True,
    )
    if not check("Compose available and configuration parses", conf.returncode == 0):
        raise SystemExit(1)
    srv = json.loads(conf.stdout)["services"]["server"]
    port = srv["ports"][0]
    check(
        "Loopback-only publication",
        len(srv["ports"]) == 1 and port["host_ip"] == "127.0.0.1",
    )
    env = srv["environment"]
    check("Supported server mode", env["MODE"] in ("bench", "simulation"))
    site = urlsplit(env["ORIGIN"])
    check(
        "Exact HTTPS origin or matching loopback",
        env["ORIGIN"] == f"http://127.0.0.1:{port['published']}"
        or (
            site.scheme == "https"
            and site.hostname
            and not (site.path or site.username or site.query or site.fragment)
        ),
    )
    check(
        "Non-root Compose user (make docker-up initializes a new .env)",
        srv["user"].split(":")[0] != "0",
    )
    data = Path(srv["volumes"][0]["source"])
    if data.is_dir():
        check(
            "Container UID owns data",
            data.stat().st_uid == int(srv["user"].split(":")[0]),
        )
        check("Private data directory", data.stat().st_mode & 0o077 == 0)
        for name in ("operator", "robot"):
            key = data / name
            if key.exists():
                check(
                    name + " key mode and length",
                    not key.is_symlink()
                    and key.stat().st_mode & 0o077 == 0
                    and key.stat().st_size >= 32,
                )
check("Native Python environment prepared", Path(".venv/bin/python").is_file())
check(
    "Native Node dependencies prepared", Path("apps/web/node_modules/.ready").exists()
)
print(
    "Use make docker-test for isolated Chromium and WebKit. Doctor does not connect to the daemon."
)
