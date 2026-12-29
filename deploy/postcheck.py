"""Administrator check from the root-owned snapshot. No credential output."""

import json
import subprocess
import sys
import urllib.request
from pathlib import Path

from verify_image import runtime


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


state = Path("/srv/tierrabot")
rev, archive, image = (state / "config/release").read_text().splitlines()
require(sys.argv[1:] == [rev], "Unexpected release")
cid = docker("compose", "ps", "-q", "server")
(info,) = json.loads(docker("inspect", cid))
host = info["HostConfig"]
(ref,) = [
    line.removeprefix("TIERRA_IMAGE=")
    for line in (state / "config/server.env").read_text().splitlines()
    if line.startswith("TIERRA_IMAGE=")
]
runtime(info, rev, image, ref)
require(info["State"]["Health"]["Status"] == "healthy", "Not healthy")
require(
    info["NetworkSettings"]["Ports"]
    == {"8000/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8000"}]},
    "Check published ports",
)
require(
    host["ReadonlyRootfs"]
    and not host["Privileged"]
    and host["RestartPolicy"]["Name"] == "unless-stopped"
    and host["Memory"] == 1073741824
    and host["NanoCpus"] == 2000000000
    and host["PidsLimit"] == 128
    and host["CapDrop"] == ["ALL"]
    and not host.get("CapAdd")
    and not host.get("Devices")
    and "no-new-privileges:true" in host["SecurityOpt"]
    and host["LogConfig"]["Config"].get("max-size") == "5m"
    and host["LogConfig"]["Config"].get("max-file") == "3",
    "Runtime limits mismatch",
)
data = state / "data"
uid, gid = map(int, info["Config"]["User"].split(":"))
require(
    uid and gid and data.stat().st_uid == uid and not data.stat().st_mode & 0o077,
    "Data owner or permissions",
)
for name in ("operator", "robot"):
    path = data / name
    require(
        path.is_file()
        and not path.is_symlink()
        and path.stat().st_uid == uid
        and not path.stat().st_mode & 0o077,
        "Credential permissions",
    )
require(
    any(
        m["Source"] == str(data) and m["Destination"] == "/app/data"
        for m in info["Mounts"]
    ),
    "Data mount mismatch",
)
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with opener.open("http://127.0.0.1:8000/health", timeout=4) as reply:
    h = json.load(reply)
require(
    h["version"] == rev
    and h["mode"] == "simulation"
    and h["idle"] is True
    and all(h[k] is False for k in ("moving", "armed", "maintenance", "actuation")),
    "Review health before use",
)
for route in ("drive", "studio", "settings", "diagnostics"):
    with opener.open("http://127.0.0.1:8000/" + route, timeout=4) as reply:
        require(b'id="root"' in reply.read(), "Missing interface")
print("Verified idle simulator", rev, "image", image, "archive", archive)
