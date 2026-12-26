"""Fail closed on unexpected first-install Compose settings, without a daemon."""

import json
import sys


def validate(config, user, image):
    if config["name"] != "tierrabot-prod" or set(config["services"]) != {"server"}:
        raise ValueError("Unexpected project or services")
    s = config["services"]["server"]
    (p,) = s["ports"]
    (v,) = s["volumes"]
    uid, gid = map(int, user.split(":"))
    if not (
        uid > 0
        and gid > 0
        and s["user"] == user
        and s["image"] == image
        and s["pull_policy"] == "never"
        and p["host_ip"] == "127.0.0.1"
        and str(p["published"]) == "8000"
        and p["target"] == 8000
        and p["protocol"] == "tcp"
        and v["type"] == "bind"
        and v["source"] == "/srv/tierrabot/data"
        and v["target"] == "/app/data"
        and not v.get("read_only")
        and s["environment"]
        == {"MODE": "simulation", "ORIGIN": "http://127.0.0.1:8000"}
        and s["read_only"]
        and s["cap_drop"] == ["ALL"]
        and s["security_opt"] == ["no-new-privileges:true"]
        and not any(
            s.get(k)
            for k in (
                "privileged",
                "cap_add",
                "devices",
                "network_mode",
                "pid",
                "entrypoint",
                "command",
            )
        )
        and s["restart"] == "unless-stopped"
        and s["pids_limit"] == 128
        and int(s["mem_limit"]) == 1073741824
        and float(s["cpus"]) == 2
        and s["logging"]["options"] == {"max-file": "3", "max-size": "5m"}
    ):
        raise ValueError("Unexpected first-install configuration")


if __name__ == "__main__":
    validate(json.load(sys.stdin), *sys.argv[1:])
