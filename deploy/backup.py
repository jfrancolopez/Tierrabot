"""Online, consistent SQLite snapshot. Executed on the host from the checkout."""

import json
import os
import sqlite3
import subprocess
import tempfile
from contextlib import closing
from pathlib import Path


def snapshot(source, dest):
    with (
        closing(
            sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True, timeout=3)
        ) as db,
        closing(sqlite3.connect(dest)) as backup,
    ):
        db.backup(backup)
        if backup.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise RuntimeError("Backup failed integrity check")


if __name__ == "__main__":
    os.umask(0o077)
    config = json.loads(
        subprocess.check_output(["docker", "compose", "config", "--format", "json"])
    )
    data = Path(config["services"]["server"]["volumes"][0]["source"])
    source = data / "simulation.db"
    if not source.is_file():
        raise SystemExit("No simulation database yet; bench data is volatile.")
    Path("backups").mkdir(mode=0o700, exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix="manual-", dir="backups"))
    snapshot(source, directory / "simulation.db")
    print("Integrity OK:", directory / "simulation.db")
