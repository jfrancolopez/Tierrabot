"""Exercise first-install policy against resolved Compose config without Docker API."""

import json
import os
import subprocess
from copy import deepcopy
from pathlib import Path

from validate_compose import validate


def main():
    image = "tierrabot-prod:policy-check"
    user = "65534:65534"
    env = {
        "PATH": os.environ["PATH"],
        "HOME": os.environ["HOME"],
        "COMPOSE_DISABLE_ENV_FILE": "1",
        "TIERRA_IMAGE": image,
        "TIERRA_UID": "65534",
        "TIERRA_GID": "65534",
        "DATA_DIR": "/srv/tierrabot/data",
    }
    raw = subprocess.check_output(
        [
            "docker",
            "compose",
            "-p",
            "tierrabot-prod",
            "-f",
            "-",
            "config",
            "--format",
            "json",
        ],
        input=Path("compose.yaml").read_bytes(),
        env=env,
    )
    baseline = json.loads(raw)
    validate(baseline, user, image)
    cases = [
        (("ports", 0, "host_ip"), "0.0.0.0"),
        (("volumes", 0, "source"), "/tmp"),
        (("environment", "MODE"), "bench"),
        (("user",), "0:0"),
        (("image",), "unreviewed:latest"),
        (("privileged",), True),
        (("devices",), ["/dev/example"]),
        (("security_opt",), []),
        (("cap_add",), ["ALL"]),
        (("logging", "options", "max-file"), "99"),
        (("mem_limit",), 0),
        (("pull_policy",), "always"),
    ]
    for path, value in cases:
        config = deepcopy(baseline)
        target = config["services"]["server"]
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        try:
            validate(config, user, image)
        except ValueError:
            continue
        raise SystemExit(f"Unexpectedly accepted {path}")
    print(f"Production template accepted, {len(cases)} unsafe changes rejected")


if __name__ == "__main__":
    main()
