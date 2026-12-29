"""Real public M2.7 manifest bytes, simulated Docker API and installer commands."""

import hashlib
import io
import json
import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deploy.verify_image import FORMATS, manifest, reference, runtime, verify

HERE = Path(__file__).resolve().parent
REV, DIGEST, CONFIG = (HERE / "m27.pin").read_text().split()
RAW = (HERE / "m27.manifest.json").read_bytes()
REF = reference(REV, DIGEST)
DESC = dict(
    mediaType="application/vnd.docker.distribution.manifest.v2+json",
    digest=DIGEST,
    size=2410,
)
IMAGE = dict(
    Id=DIGEST,
    RepoDigests=[REF],
    Descriptor=DESC,
    Architecture="amd64",
    Os="linux",
    Config=dict(
        Labels={"org.opencontainers.image.revision": REV},
        Env=["TIERRA_VERSION=" + REV],
        WorkingDir="/app",
        Cmd="python -m uvicorn apps.server.main:app --host 0.0.0.0 --port 8000 --ws-max-size 32768".split(),
    ),
)


def sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


class Identity(unittest.TestCase):
    def test_stores(self):
        self.assertEqual(sha(RAW), DIGEST)
        self.assertEqual(json.loads(RAW)["config"]["size"], 8053)
        classic = IMAGE | {"Id": CONFIG}
        del classic["Descriptor"]
        for image in (classic, IMAGE, IMAGE | {"Id": CONFIG}):
            for ending in (b"", b"\n", b"\r\n"):
                with patch(
                    "subprocess.check_output", return_value=RAW + ending
                ) as fetch:
                    self.assertEqual(
                        verify(image, REV, DIGEST, expected=CONFIG), image["Id"]
                    )
                    fetch.assert_called_once_with(
                        ["docker", "buildx", "imagetools", "inspect", "--raw", REF],
                        timeout=60,
                    )
                    fetch.reset_mock()
                    self.assertEqual(
                        verify(image, REV, DIGEST, recorded=image["Id"]), image["Id"]
                    )
                    fetch.assert_not_called()

    def test_reject_conflicts(self):
        other = sha(b"wrong")
        with patch("subprocess.check_output", return_value=RAW):
            for change in [
                dict(Id=other),
                dict(Os="windows"),
                dict(Architecture="arm64"),
                dict(RepoDigests=[REF.replace("tierrabot", "other")]),
                dict(RepoDigests=[REF.split("@")[0] + ":main"]),
                dict(Descriptor=None),
                dict(Descriptor=DESC | dict(digest=other)),
                dict(Descriptor=DESC | dict(size=1)),
                dict(Descriptor=DESC | dict(mediaType="index")),
                dict(Id=CONFIG, Descriptor=DESC | dict(digest=other)),
            ]:
                with self.subTest(change=change), self.assertRaises(ValueError):
                    verify(IMAGE | change, REV, DIGEST, expected=CONFIG)
            for args in [dict(expected=other), dict(recorded=CONFIG), {}]:
                with self.assertRaises(ValueError):
                    verify(IMAGE, REV, DIGEST, **args)
            with self.assertRaises(ValueError):
                verify(IMAGE, "b" * 40, DIGEST, expected=CONFIG)
            with self.assertRaises(ValueError):
                verify(
                    {k: v for k, v in IMAGE.items() if k != "Descriptor"},
                    REV,
                    DIGEST,
                    expected=CONFIG,
                )

    def test_raw_manifest(self):
        doc = json.loads(RAW)
        for change in [
            dict(config=None),
            dict(config={}),
            dict(config=doc["config"] | dict(mediaType="unknown")),
            dict(mediaType="application/vnd.oci.image.index.v1+json"),
            dict(manifests=[]),
            dict(schemaVersion=1),
            dict(layers=[]),
        ]:
            raw = json.dumps(doc | change).encode()
            with self.subTest(change=change), self.assertRaises(ValueError):
                manifest(raw, sha(raw), CONFIG, None)
        for raw in (b"{", b'{"config":{}, "config":{}}'):
            with self.assertRaises(ValueError):
                manifest(raw, sha(raw), CONFIG, None)
        for raw in (RAW + b" ", RAW.replace(b"8053", b"8054"), RAW + b"\n\n"):
            with self.assertRaisesRegex(ValueError, "SHA256"):
                manifest(raw, DIGEST, CONFIG, DESC)
        oci = "application/vnd.oci.image.manifest.v1+json"
        doc["mediaType"] = oci
        doc["config"]["mediaType"] = FORMATS[oci]
        raw = json.dumps(doc).encode() + b"\n"
        manifest(raw + b"\n", sha(raw), CONFIG, None)
        with patch(
            "subprocess.check_output",
            side_effect=subprocess.CalledProcessError(1, "docker"),
        ):
            with self.assertRaisesRegex(ValueError, "GHCR"):
                verify(IMAGE, REV, DIGEST, expected=CONFIG)

    def test_runtime(self):
        info = dict(
            Image=DIGEST,
            ImageManifestDescriptor=DESC,
            Config=dict(Image=REF, Labels=IMAGE["Config"]["Labels"]),
        )
        runtime(info, REV, DIGEST, REF)
        runtime(info | dict(Image=CONFIG), REV, CONFIG, REF)
        with self.assertRaises(ValueError):
            runtime(info, REV, CONFIG, REF)
        with self.assertRaises(ValueError):
            runtime(info, REV, DIGEST, REF + ":other")
        with self.assertRaises(ValueError):
            runtime(
                info | dict(ImageManifestDescriptor=DESC | dict(digest=CONFIG)),
                REV,
                DIGEST,
                REF,
            )

    def test_first_install_boundary(self):
        # Execute only the inventory/staging prefix, with all host paths
        # redirected and Docker, NSS, systemd and listeners simulated.
        prefix, boundary, _ = (
            (HERE / "install-debian.sh").read_text().partition("\nuseradd ")
        )
        self.assertTrue(boundary)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for d in [
                "opt/tierrabot",
                "srv/tierrabot/data",
                "srv/tierrabot/secrets",
                "srv/tierrabot/config",
                "srv/tierrabot/backups",
                "run",
            ]:
                (root / d).mkdir(parents=True, exist_ok=True)
            script = (
                prefix.replace("$EUID == 0", f"$EUID == {os.geteuid()}")
                .replace("/opt/", tmp + "/opt/")
                .replace("/srv/", tmp + "/srv/")
                .replace("/run/tierrabot-install.lock", tmp + "/run/lock")
                .replace("/etc/os-release", tmp + "/os-release")
            )
            (root / "os-release").write_text("VERSION_CODENAME=trixie\n")
            (root / "info").write_text(json.dumps([IMAGE]))
            (root / "raw").write_bytes(RAW)
            for name, body in {
                "hostname": "echo tierrabot",
                "dpkg": "echo amd64",
                "ss": "exit 0",
                "getent": "exit 2",
                "systemctl": "[[ $3 == docker ]]",
                "docker": """
echo "$*" >> "$ROOT/log"
case $1 in
 version|compose|ps|build|run|pull) exit 0;;
 buildx) if [[ $2 == imagetools ]]; then cat "$ROOT/raw"; fi;;
 image)
   if [[ $2 == ls ]]; then exit 0
   elif [[ $3 == --format ]]; then echo "$ID"
   else cat "$ROOT/info"; fi;;
 *) exit 1;;
esac""",
            }.items():
                cmd = root / name
                cmd.write_text("#!/bin/bash\n" + body + "\n")
                cmd.chmod(0o700)
            buf = io.BytesIO()
            with tarfile.open(
                fileobj=buf, mode="w", pax_headers={"comment": REV}
            ) as tar:
                for name in ("m27.pin", "verify_image.py"):
                    tar.add(HERE / name, arcname="deploy/" + name)
            data = buf.getvalue()
            log = root / "log"

            def stage(method, success):
                log.write_text("")
                p = subprocess.run(
                    ["bash", "-c", script, "test", REV, sha(data)[7:], method],
                    input=data,
                    env=dict(PATH=tmp + ":" + os.environ["PATH"], ROOT=tmp, ID=DIGEST),
                    capture_output=True,
                    timeout=15,
                )
                self.assertEqual(p.returncode == 0, success, p.stderr)
                self.assertEqual("build --target tests" in log.read_text(), success)
                self.assertEqual("run --rm --network none" in log.read_text(), success)

            preserved = root / "opt/.tierra-build-ihCIUNyz.tar"
            preserved.write_bytes(b"original")
            (root / "raw").write_bytes(RAW + b"tamper")
            stage("pinned", False)
            (root / "raw").write_bytes(RAW)
            stage("pinned", True)
            self.assertNotIn("build --target server", log.read_text())
            stage("source", True)
            self.assertIn("build --target server", log.read_text())
            self.assertNotIn("imagetools", log.read_text())
            (root / "srv/tierrabot/data/existing").touch()
            stage("pinned", False)
            self.assertNotIn("pull", log.read_text())
            self.assertEqual(preserved.read_bytes(), b"original")
