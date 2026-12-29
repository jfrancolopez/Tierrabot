"""Exercise the real shell updater against disposable process and SQLite fixtures."""

import hashlib
import io
import json
import os
import sqlite3
import subprocess
import tarfile
import tempfile
import unittest
import urllib.request
from contextlib import closing
from pathlib import Path

from deploy.check import registry
from deploy.verify_image import reference, verify

SCRIPT = Path(__file__).with_name("update.sh").resolve()
FAKE = """#!/usr/bin/env python3
import json,sys
from pathlib import Path
args=sys.argv[1:]
case=Path('case').read_text()
state=Path('image')
lock=Path('data/maintenance').exists()
image=state.read_text()
ref=lambda c:'sha256:'+c*64
prod=Path('config/release').exists()
repo="ghcr.io/jfrancolopez/tierrabot" if prod else "test"
candidate=Path('next.digest').read_text() if prod else ref('b')
containerd=Path('containerd').exists()
def registry_ref(c):
    return repo+'@'+(candidate if c=='b' else ref('d' if prod else c))
def local(c):
    return registry_ref(c).split('@')[1] if containerd else ref(c)
if sys.argv[0].endswith("curl"):
    active=case in ['lease','armed','manual','active','paused','connected','disconnect'] or (case=='race' and lock)
    if case=='disconnect': Path('case').write_text('idle')
    print(json.dumps(dict(v=1,version=image*40,mode='simulation' if prod else 'bench' if case=='connected' else 'simulation',idle=not active,armed=case in ('armed','manual'),moving=case in ('active','manual'),maintenance=lock,actuation=False)))
elif args[:2]==['compose','config']:
    print(json.dumps(dict(services=dict(server=dict(ports=[dict(published=8000)],volumes=[dict(source=str(Path('data').resolve()))])))))
elif args[:2]==['compose','ps']: print('changed' if lock and case=='restart' else 'cid')
elif args[0]=='inspect': print((registry_ref(image) if prod else 'test:baseline') if 'Config.Image' in args[2] else local(image))
elif args[0]=='pull' and prod:
    assert not Path('offline').exists()
    assert args[1:]==['--platform','linux/amd64',registry_ref('b')]
elif args[0]=='buildx' and prod:
    assert args[1:]==['imagetools','inspect','--raw',registry_ref('b')]
    assert not Path('offline').exists()
    sys.stdout.buffer.write(Path('manifest').read_bytes())
elif args[:2]==['image','inspect']:
    c='b' if args[-1]=='test:main' or args[-1].endswith(candidate) else 'a'
    if len(args)==3 and prod:
        config=dict(Labels={'org.opencontainers.image.revision':c*40},Env=['TIERRA_VERSION='+c*40],
            WorkingDir='/app',Cmd='python -m uvicorn apps.server.main:app --host 0.0.0.0 --port 8000 --ws-max-size 32768'.split())
        info=dict(Id=local(c),Os='linux',Architecture='amd64',Config=config,RepoDigests=[registry_ref(c)])
        if containerd:
            info['Descriptor']=dict(digest=local(c),size=2410,mediaType='application/vnd.docker.distribution.manifest.v2+json')
        print(json.dumps([info]))
    elif 'RepoDigests' in str(args):
        if case!='missing':print(registry_ref(c))
    else:print(local(c))
elif args[:2]==['compose','down']:assert lock
elif args[:2]==['compose','up']:
    import os
    assert lock
    c='b' if os.environ['TIERRA_IMAGE']==registry_ref('b') else 'a'
    state.write_text(c)
    if case=='failure' and c=='b':
        Path('data/simulation.db').write_text('corrupt')
        sys.exit(1)
else:sys.exit(2)
"""


class Update(unittest.TestCase):
    def test_pinned_archive(self):
        root = self.root

        def git(*args):
            return subprocess.check_output(
                [
                    "git",
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@localhost",
                    *args,
                ],
                cwd=root,
                text=True,
            ).strip()

        git("init", "-q", "-b", "main")
        (root / "deploy").mkdir()
        for name in (
            "deploy/install-debian.sh",
            "deploy/release.sh",
            "deploy/validate_compose.py",
            "deploy/verify_image.py",
            "deploy/postcheck.py",
            "Dockerfile",
            "compose.yaml",
        ):
            (root / name).write_bytes((SCRIPT.parent.parent / name).read_bytes())
        git("add", "deploy", "compose.yaml", "Dockerfile")
        git("commit", "-qm", "application")
        app = git("rev-parse", "HEAD")
        pin = root / "deploy/m27.pin"
        digest = "sha256:" + "d" * 64

        def check(value, accepted):
            pin.write_text(f"{app} {value} sha256:{'a' * 64}\n")
            git("add", "deploy", "Dockerfile")
            git("commit", "-qm", "snapshot")
            result = subprocess.run(
                [
                    "bash",
                    "deploy/release.sh",
                    "dry-run-pinned",
                    git("rev-parse", "HEAD"),
                ],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=20,
            )
            self.assertEqual(result.returncode == 0, accepted, result.stderr)
            if accepted:
                self.assertIn(reference(app, digest), result.stdout)

        check("main", False)
        check(digest, True)
        (root / "Dockerfile").write_text("FROM scratch\n")
        check(digest, False)

    def test_pinned_preflight(self):
        rev = "a" * 40
        digest = "sha256:" + "c" * 64
        ref = reference(rev, digest)
        config = dict(
            Labels={"org.opencontainers.image.revision": rev},
            Env=["TIERRA_VERSION=" + rev],
            WorkingDir="/app",
            Cmd="python -m uvicorn apps.server.main:app --host 0.0.0.0 --port 8000 --ws-max-size 32768".split(),
        )
        image = dict(
            Id="sha256:" + "b" * 64,
            Os="linux",
            Architecture="amd64",
            Config=config,
            RepoDigests=[ref],
        )
        saved = image["Id"]
        self.assertEqual(verify(image, rev, digest, recorded=saved), saved)
        for patch in [
            dict(Architecture="arm64"),
            dict(RepoDigests=[]),
            dict(Id="bad"),
            *(
                dict(Config=config | change)
                for change in [
                    dict(Cmd=[]),
                    dict(Entrypoint=["other"]),
                    dict(Env=[]),
                    dict(WorkingDir="/"),
                ]
            ),
        ]:
            with self.assertRaises(ValueError):
                verify(image | patch, rev, digest, recorded=saved)
        for bad in ["main", digest[:-1], digest + "0", "latest", ref]:
            with self.assertRaises(ValueError):
                reference(rev, bad)
        with self.assertRaises(ValueError):
            verify(image, "d" * 40, digest, recorded=saved)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("docker", "curl"):
            p = self.root / name
            p.write_text(FAKE)
            p.chmod(0o700)
        self.image = self.root / "image"
        self.image.write_text("a")
        (self.root / "data").mkdir()
        self.db = self.root / "data/simulation.db"
        self.lock = self.root / "data/maintenance"
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("create table original(x)")

    def check(self, case, code, op="offline"):
        (self.root / "case").write_text(case)
        p = subprocess.run(
            ["bash", str(SCRIPT), op],
            cwd=self.root,
            env={
                "TIERRA_REPO": "test",
                "PATH": str(self.root) + ":" + os.environ["PATH"],
            },
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        self.assertEqual(p.returncode, code, p.stderr)
        if code:
            self.assertEqual(self.image.read_text(), "a")
        return p.stderr

    def test_deferrals(self):
        for case in (
            "lease",
            "armed",
            "manual",
            "active",
            "paused",
            "connected",
            "disconnect",
            "race",
            "restart",
        ):
            with self.subTest(case=case):
                self.check(case, 75)
                self.assertFalse(self.lock.exists())

    def test_digest_and_lock(self):
        self.assertIn("candidate-repository-digest", self.check("missing", 1))
        self.lock.touch()
        self.check("idle", 1)
        self.assertTrue(self.lock.exists())

    def test_backup_failure(self):
        self.db.write_text("broken")
        self.check("idle", 1)
        self.assertTrue(self.lock.exists())

    def test_loopback_registry(self):
        server, register = registry(self.root)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f"http://127.0.0.1:{server.server_port}/v2/tierra/"
        archive = self.root / "fixture.tar"
        with tarfile.open(archive, "w") as tar:
            for name, body in [
                ("manifest.json", b'[{"Config":"config","Layers":["one","two"]}]'),
                ("config", b"{}"),
                ("one", b"layer"),
                ("two", b"\x1f\x8btest"),
            ]:
                info = tarfile.TarInfo(name)
                info.size = len(body)
                tar.addfile(info, io.BytesIO(body))
        register(archive, "main")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url + "manifests/main", timeout=2) as response:
            raw = response.read()
            digest = response.headers["Docker-Content-Digest"]
            self.assertEqual(digest, "sha256:" + hashlib.sha256(raw).hexdigest())
        with opener.open(url + "manifests/" + digest, timeout=2) as response:
            self.assertEqual(raw, response.read())
        manifest = json.loads(raw)
        for item in [manifest["config"], *manifest["layers"]]:
            with opener.open(url + "blobs/" + item["digest"], timeout=2) as response:
                data = response.read()
                self.assertEqual(
                    item["digest"], "sha256:" + hashlib.sha256(data).hexdigest()
                )
                self.assertEqual(item["size"], len(data))

    def test_restore(self):
        self.check("failure", 1)
        self.assertFalse(self.lock.exists())
        self.check("idle", 0)
        self.assertEqual(self.image.read_text(), "b")
        self.check("idle", 0, "rollback")
        self.assertEqual(self.image.read_text(), "a")
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("select * from original")

    def test_snapshot_update(self):
        self.snapshot_update(False)

    def test_snapshot_containerd(self):
        self.snapshot_update(True)

    def snapshot_update(self, containerd):
        if containerd:
            (self.root / "containerd").touch()
        # Relocate absolute paths and the uid check in a disposable script copy.
        script = self.root / "update.sh"
        script.write_text(
            SCRIPT.read_text()
            .replace("/opt/tierrabot", str(self.root))
            .replace("/srv/tierrabot", str(self.root))
            .replace("$EUID == 0", f"$EUID == {os.geteuid()}", 1)
        )
        deploy = self.root / "deploy"
        deploy.mkdir()
        (deploy / "verify_image.py").symlink_to(SCRIPT.with_name("verify_image.py"))
        (deploy / "postcheck.py").write_text(
            "from pathlib import Path\nimport sys\n"
            "assert Path('image').read_text()*40 == sys.argv[1]\n"
        )
        cfg = self.root / "config"
        cfg.mkdir()
        envfile = cfg / "server.env"
        (self.root / ".env").symlink_to(envfile)
        record = cfg / "release"
        raw = (
            SCRIPT.with_name("m27.manifest.json")
            .read_bytes()
            .replace(
                SCRIPT.with_name("m27.pin").read_bytes().split()[2],
                b"sha256:" + b"b" * 64,
            )
        )
        digest = "sha256:" + hashlib.sha256(raw).hexdigest()
        (self.root / "manifest").write_bytes(raw)
        (self.root / "next.digest").write_text(digest)

        def pin(c):
            return digest if c == "b" else "sha256:" + "d" * 64

        def settings(c):
            return f"VERSION={c * 40}\nTIERRA_IMAGE={reference(c * 40, pin(c))}\n"

        def release(c):
            local = pin(c) if containerd else "sha256:" + c * 64
            return f"{c * 40}\n{'c' * 64}\n{local}\n"

        envfile.write_text(settings("a"))
        record.write_text(release("a"))

        def run(case, code, *args):
            (self.root / "case").write_text(case)
            result = subprocess.run(
                ["bash", str(script), *args],
                cwd=self.root,
                env={"PATH": str(self.root) + ":" + os.environ["PATH"]},
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(result.returncode, code, result.stderr)
            self.assertFalse(self.lock.exists())

        candidate = ("pinned", "b" * 40, digest, "sha256:" + "b" * 64)
        run("idle", 1, "pinned", "b" * 40, "main")
        run("lease", 75, *candidate)
        run("idle", 1, *candidate[:-1], "sha256:" + "c" * 64)
        run("failure", 1, *candidate)
        self.assertEqual(record.read_text(), release("a"))
        run("idle", 0, *candidate)
        self.assertEqual(record.read_text(), release("b"))
        self.assertEqual(envfile.read_text(), settings("b"))
        (self.root / "offline").touch()
        snap = self.root / "backups/previous.db"
        raw = snap.read_bytes()
        snap.write_bytes(b"unexpected")
        run("idle", 1, "rollback")
        self.assertEqual(self.image.read_text(), "b")
        snap.write_bytes(raw)
        run("idle", 0, "rollback")
        self.assertEqual(record.read_text(), release("a"))
        self.assertEqual(envfile.read_text(), settings("a"))
        run("idle", 1, "rollback")
