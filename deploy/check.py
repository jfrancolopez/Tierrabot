"""Isolated real Compose exercise. No access to the checkout's data or .env."""

import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path


def check(root):
    name = "tierra-check-" + secrets.token_hex(5)
    for file in (
        "Dockerfile",
        ".dockerignore",
        "compose.yaml",
        "requirements.txt",
        ".env.example",
        "apps/web/index.html",
        "apps/web/public/drive.webmanifest",
        "apps/web/package.json",
        "apps/web/package-lock.json",
        "apps/web/tsconfig.json",
        "deploy/backup.py",
        "deploy/update.sh",
        "deploy/init.py",
        "deploy/probe.py",
        "deploy/proxy-probe.py",
        "deploy/Caddyfile",
    ):
        dest = root / file
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, dest)
    for path in ("apps/server", "apps/web/src", "protocol"):
        shutil.copytree(path, root / path, ignore=shutil.ignore_patterns("__pycache__"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    env = {
        k: v for k, v in os.environ.items() if not k.startswith(("COMPOSE_", "TIERRA_"))
    }
    env.update(
        HOST_PORT=str(port),
        ORIGIN=url,
        COMPOSE_PROJECT_NAME=name,
        MODE="simulation",
        DATA_DIR="./data",
        TIERRA_IMAGE=name + ":baseline",
        TIERRA_REPO=name,
        VERSION="baseline",
    )

    def cmd(*args, expected=0):
        p = subprocess.run(
            args,
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=240,
        )
        if p.returncode != expected:
            raise RuntimeError(f"{args}: {p.returncode} {p.stdout[-1500:]}")
        return p.stdout.strip()

    def dc(*args):
        return cmd("docker", "compose", *args)

    def fetch(path):
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(
            url + path, timeout=3
        ) as r:
            return r.read().decode()

    def health(version):
        status = json.loads(fetch("/health"))
        assert (
            status["version"] == version
            and status["idle"]
            and not status["maintenance"]
            and not status["actuation"]
        ), status

    def client(phase):
        # A separate cgroup keeps the observer's cost out of server stats.
        cid = dc("ps", "-q", "server")
        with (root / "deploy/probe.py").open() as script:
            return subprocess.Popen(
                [
                    "docker",
                    "run",
                    "--rm",
                    "-i",
                    "--network",
                    "container:" + cid,
                    "--user",
                    f"{os.getuid()}:{os.getgid()}",
                    "--cap-drop",
                    "ALL",
                    "--read-only",
                    "-e",
                    "ORIGIN",
                    "-v",
                    f"{root}/data/operator:/app/data/operator:ro",
                    name + ":baseline",
                    "python",
                    "-",
                    phase,
                ],
                cwd=root,
                env=env,
                stdin=script,
            )

    def verify(phase):
        assert client(phase).wait(20) == 0, phase

    def usage(label):
        cid = dc("ps", "-q", "server")
        print(
            label,
            cmd(
                "docker",
                "stats",
                "--no-stream",
                "--format",
                "{{.CPUPerc}} {{.MemUsage}}",
                cid,
            ),
            flush=True,
        )

    try:
        cmd("python3", "deploy/init.py")
        dc("up", "--build", "-d", "--wait", "--wait-timeout", "60")
        health("baseline")
        paths = re.findall(r'["\'](/assets/[^"\']+)["\']', fetch("/"))
        assert {Path(p).suffix for p in paths} == {".js", ".css"}
        for path in paths:
            assert len(fetch(path)) > 500
        print("Health and compiled assets OK", flush=True)
        usage("Idle")
        env.update(TIERRA_IMAGE=name + ":main", VERSION="candidate")
        dc("build", "server")
        env["TIERRA_IMAGE"] = name + ":baseline"
        active = client("run")
        for _ in range(50):
            if json.loads(fetch("/health"))["moving"]:
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("motion missing")
        usage("Moving")
        cmd("bash", "deploy/update.sh", "offline", expected=75)
        assert active.wait(20) == 0
        health("baseline")
        print("Authentication, controls, active deferral and map save OK", flush=True)
        print(cmd("python3", "deploy/backup.py"))
        dc("restart", "server")
        dc("up", "--no-build", "-d", "--wait")
        health("baseline")
        verify("load")
        logs = dc("logs", "--no-color")
        assert "Application shutdown complete" in logs and "Traceback" not in logs
        for key in ("operator", "robot"):
            assert (root / "data" / key).read_text().strip() not in logs
        before = dc("ps", "-q", "server")
        dc("stop", "server")
        # No running container: image identification must fail before maintenance.
        cmd("bash", "deploy/update.sh", "offline", expected=1)
        assert not (root / "data/maintenance").exists()
        dc("up", "-d", "--force-recreate", "--no-build", "--wait")
        assert dc("ps", "-q", "server") != before
        verify("load")
        print(
            "Restart, logs, graceful shutdown, persistence and recreation OK",
            flush=True,
        )
        cmd("bash", "deploy/update.sh", "offline")
        health("candidate")
        verify("change")
        cmd("bash", "deploy/update.sh", "rollback")
        health("baseline")
        verify("load")
        print("Local image digest update and SQLite rollback OK", flush=True)
        # The disposable candidate reports unknown actuation status despite HTTP 200.
        source = root / "apps/server/main.py"
        source.write_text(
            source.read_text().replace('"actuation": False', '"actuation": None')
        )
        env.update(TIERRA_IMAGE=name + ":main", VERSION="incompatible")
        dc("build", "server")
        env["TIERRA_IMAGE"] = name + ":baseline"
        cmd("bash", "deploy/update.sh", "offline", expected=1)
        health("baseline")
        verify("load")
        print("Incompatible health automatically rolled back OK", flush=True)
        env["TIERRA_IMAGE"] = name + ":baseline"
        # Existing healthy server, unavailable health endpoint for maintenance check.
        env["HOST_PORT"] = "0"
        cmd("bash", "deploy/update.sh", "offline", expected=75)
        env["HOST_PORT"] = str(port)
        health("baseline")
        env["MODE"] = "bench"
        dc("up", "-d", "--no-build", "--wait")
        verify("bench")
        print("Bench unavailable and arm/motion rejected OK", flush=True)
        env["ORIGIN"] = "https://localhost:8443"
        dc("up", "-d", "--no-build", "--wait")
        cid = dc("ps", "-q", "server")
        cmd(
            "docker",
            "run",
            "--rm",
            "-d",
            "--name",
            name + "-proxy",
            "--network",
            "container:" + cid,
            "-v",
            f"{root}/deploy/Caddyfile:/etc/caddy/Caddyfile:ro",
            "-e",
            "LAN_HOST=localhost",
            "-e",
            "LAN_PORT=8443",
            "-e",
            "HOST_PORT=8000",
            "caddy:2-alpine@sha256:003a97808e781aa9f7e75cc2f43d34d461099031faf5e20faefb9f61126836f0",
        )
        try:
            for _ in range(50):
                try:
                    ca = cmd(
                        "docker",
                        "exec",
                        name + "-proxy",
                        "cat",
                        "/data/caddy/pki/authorities/local/root.crt",
                    )
                    if "BEGIN CERTIFICATE" in ca:
                        break
                except RuntimeError:
                    pass
                time.sleep(0.1)
            else:
                raise RuntimeError("No test CA")
            (root / "data/test-ca.crt").write_text(ca + "\n")
            with (root / "deploy/proxy-probe.py").open() as script:
                subprocess.run(
                    ["docker", "compose", "exec", "-T", "server", "python", "-"],
                    cwd=root,
                    env=env,
                    stdin=script,
                    check=True,
                    timeout=25,
                )
            print("Caddy HTTPS / browser WSS / robot WSS OK", flush=True)
        finally:
            cmd("docker", "stop", name + "-proxy")
    finally:
        dc("down", "--timeout", "10")
        for tag in ("baseline", "main"):
            subprocess.run(
                ["docker", "image", "rm", name + ":" + tag],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="tierrabot-check-") as temp:
        check(Path(temp))
