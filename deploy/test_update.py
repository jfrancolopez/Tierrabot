"""Exercise the real shell updater against disposable process and SQLite fixtures."""

import json
import os
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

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
if sys.argv[0].endswith("curl"):
    active=case in ['lease','armed','manual','active','paused','connected','disconnect'] or (case=='race' and lock)
    if case=='disconnect': Path('case').write_text('idle')
    print(json.dumps(dict(v=1,mode='bench' if case=='connected' else 'simulation',idle=not active,armed=case in ('armed','manual'),moving=case in ('active','manual'),maintenance=lock,actuation=False)))
elif args[:2]==['compose','config']:
    print(json.dumps(dict(services=dict(server=dict(ports=[dict(published=8000)],volumes=[dict(source=str(Path('data').resolve()))])))))
elif args[:2]==['compose','ps']: print('changed' if lock and case=='restart' else 'cid')
elif args[0]=='inspect': print('test:baseline' if 'Config.Image' in args[2] else ref(image))
elif args[:2]==['image','inspect']:
    c='b' if args[-1]=='test:main' or args[-1].endswith('b'*64) else 'a'
    if 'RepoDigests' in str(args):
        if case!='missing':print('test@'+ref(c))
    else:print(ref(c))
elif args[:2]==['compose','down']:assert lock
elif args[:2]==['compose','up']:
    import os
    assert lock
    c=os.environ['TIERRA_IMAGE'][-1]
    state.write_text(c)
    if case=='failure' and c=='b':
        Path('data/simulation.db').write_text('corrupt')
        sys.exit(1)
else:sys.exit(2)
"""


class Update(unittest.TestCase):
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
        with sqlite3.connect(self.db) as db:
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

    def test_restore(self):
        self.check("failure", 1)
        self.assertFalse(self.lock.exists())
        self.check("idle", 0)
        self.assertEqual(self.image.read_text(), "b")
        self.check("idle", 0, "rollback")
        self.assertEqual(self.image.read_text(), "a")
        with sqlite3.connect(self.db) as db:
            db.execute("select * from original")
