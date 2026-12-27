"""Read-only preflight for a previously pulled, reviewed GHCR release."""

import json
import re
import subprocess
import sys

REPO = "ghcr.io/jfrancolopez/tierrabot"


def reference(revision, digest):
    if not re.fullmatch("[0-9a-f]{40}", revision) or not re.fullmatch(
        "sha256:[0-9a-f]{64}", digest
    ):
        raise ValueError("Supply the full reviewed commit and manifest digest")
    return REPO + "@" + digest


def verify(info, revision, digest):
    ref = reference(revision, digest)
    config = info["Config"]
    if not (
        ref in info["RepoDigests"]
        and re.fullmatch("sha256:[0-9a-f]{64}", info["Id"])
        and info["Os"] == "linux"
        and info["Architecture"] == "amd64"
        and config["Labels"]["org.opencontainers.image.revision"] == revision
        and [v for v in config["Env"] if v.startswith("TIERRA_VERSION=")]
        == ["TIERRA_VERSION=" + revision]
        and not config.get("Entrypoint")
        and config["WorkingDir"] == "/app"
        and config["Cmd"]
        == [
            "python",
            "-m",
            "uvicorn",
            "apps.server.main:app",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--ws-max-size",
            "32768",
        ]
    ):
        raise ValueError("Unexpected image identity or runtime settings")
    return info["Id"]


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(
            "Usage: python3 deploy/verify_image.py FULL_COMMIT sha256:MANIFEST_DIGEST"
        )
    rev, digest = sys.argv[1:]
    ref = reference(rev, digest)
    (info,) = json.loads(
        subprocess.check_output(["docker", "image", "inspect", ref], timeout=15)
    )
    print("Verified local image", ref, rev, verify(info, rev, digest))
