"""Prepare a local Compose environment once. Never rewrite existing keys or config."""

import os
import pwd
from pathlib import Path

os.umask(0o077)
env = Path(".env")
if not env.exists():
    with env.open("x") as out:
        out.write(Path(".env.example").read_text())
        print(
            f"TIERRA_UID={os.getuid()}\nTIERRA_GID={pwd.getpwuid(os.getuid()).pw_gid}",
            file=out,
        )
Path("data").mkdir(mode=0o700, exist_ok=True)
