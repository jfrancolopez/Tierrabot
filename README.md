# Tierrabot

[Start here](docs/START-HERE.md) · [Printable assembly sheet](docs/hardware/00-assembly.md) · [Wiring diagram](docs/hardware/bench.svg) · [Bench reference](docs/hardware/01-bench.md)

[Drive, Studio and scenario controls](docs/drive-studio.md) · [First Pi and Uno session](docs/hardware/04-first-telemetry.md)

Optional US Letter PDF: after `make setup`, run `uv run --no-project --python 3.12 --with markdown==3.9 --with playwright==1.66.1 python deploy/print-bench.py` to create `.local/bench.pdf`. Keep workshop notes private.

Supervised LAN rover prototype. Simulation and read-only USB diagnostics only.

## Start locally

Linux checkout root, Docker Engine + Compose, Git, Make and Python 3.11+:

```sh
make doctor
make docker-up
curl -fsS http://127.0.0.1:8000/health
cat data/operator
```

Open http://127.0.0.1:8000 and paste the key privately. Take control → Arm → hold ↑, release to cancel. Space stops and disarms. Default mode is SIMULATION. Stop one server before starting another. For the diagnostics page with synthetic readings run `make docker-down` then `make bench` with native prerequisites. For Pi USB diagnostics use [first telemetry](docs/hardware/04-first-telemetry.md). No motor controls exist in either diagnostics mode.

## Command index

[M2.7 controller guide and local QA report](docs/m27.md)

[M2.6 QA, synthetic terrain and design comparison](docs/m26.md)

[Coverage in ten steps, measurements and acceptance checklist](docs/coverage.md)

Dedicated Debian VM: [first installation and SSH access](docs/deployment/02-linux-server.md) · [private iPhone setup](docs/deployment/03-network-access.md) · [restore](docs/deployment/04-backup-rollback.md). Run local development targets only in the development checkout.

|Command|Purpose|
|---|---|
|`make doctor`|Read-only prerequisites, access and configuration checks.|
|`bash deploy/release.sh preflight`|Read-only Debian inventory.|
|`bash deploy/release.sh dry-run-pinned FULL_SNAPSHOT_COMMIT`|[M2.8 administrator guide](docs/deployment/06-debian-release.md): M2.7 image, first install, backup, update and rollback.|
|`python3 deploy/check_release.py`|Check the production Compose template and rejection cases without Docker daemon access.|
|`bash deploy/release.sh dry-run FULL_COMMIT`|Check a specific release archive and Compose syntax. Follow the administrator guide before installation.|
|`make setup`|Native Python 3.12, npm and Playwright setup with uv and Node.|
|`make web`|Type-check and compile React assets.|
|`make sim`|Native loopback simulator; Ctrl-C to stop.|
|`make bench`|Native Linux PTY → agent → simulated bench dashboard, no hardware.|
|`make test`|Native tests including browsers. Report any missing WebKit libraries.|
|`TIERRA_QA=1 REQUIRE_WEBKIT=1 make test`|Native suite and local `.local/m27/report.html` with synthetic screenshots.|
|`python3 -m unittest deploy.test_update deploy.test_identity`|Isolated image identity, installation, deferral, rollback and registry tests.|
|`python3 deploy/verify_image.py FULL_COMMIT sha256:MANIFEST_DIGEST --config sha256:CONFIG_DIGEST`|[Check a staged GHCR image against the registry](docs/deployment/06-debian-release.md).|
|`.venv/bin/python -m tests.soak`|Bounded local simulator STOP and planning measurements.|
|`make firmware`|PlatformIO 6.2.0 diagnostic Uno compile only.|
|`make docker-build`|Build the server image only.|
|`make docker-up`|Initialize missing config, build and wait for healthy local server.|
|`make docker-down`|Remove stack, retain data.|
|`make logs` / `make status`|Recent container logs / health and ports.|
|`make backup`|Consistent private simulation SQLite backup and integrity check.|
|`make docker-test`|Isolated Python, C++ harness, Chromium and WebKit suite.|
|`make docker-check`|Disposable Compose, auth, restart, stats, update/restore and TLS drill.|

[Local prerequisites](docs/deployment/01-local-development.md) · [Dedicated server](docs/server.md) · [Pi and Uno](docs/robot.md) · [Status](docs/STATUS.md) · [Audit](docs/AUDIT.md) · [Roadmap](docs/ROADMAP.md) · [Decisions](docs/decisions.md)
