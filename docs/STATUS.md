# Progress

## M2.1 • 2026-12-20 · local infrastructure verified

First incomplete gate: [dedicated host and phone validation](ROADMAP.md). [Audit](AUDIT.md) · [deployment](server.md) · [printable assembly](hardware/00-assembly.md). No physical movement, deployment, push or upload. All Docker trial stacks stopped. Existing `data/` was not used for Docker tests.

|Command / scope|Evidence|
|---|---|
|`make doctor`, `id`, `getent group docker`, `docker context ls`, socket and systemd checks|Existing process lacked supplementary Docker group. Membership already present in system database. `newgrp docker` reached system Engine 29.10.1 via socket activation, Compose 5.8.1, local amd64, containerd image store. No active rootless service/socket or global permission changes. Doctor also identified the previous development data directory's permissive mode; restrict to owner before shared use.|
|Fresh local clone at `ef56e68`: `make docker-test`|**29 passed in 28.38 s**. Network-disabled test container, no host venv, browser path or compatibility library required. Includes Chromium desktop and touch, WebKit touch, firmware source against fake pins, PTY replug, malformed/replayed packets, stale pair removal, recovery, map revisions, lease, fixture replay and SQLite faults.|
|`make test` on Arch host|28 passed, 1 skipped (native WebKit runtime). Earlier synchronous TLS probe intermittently timed out. Converted TLS checks to the asyncio transport used by the agent, retaining rejection of untrusted CA. Container suite requires WebKit.|
|`make docker-check` at `ef56e68`|Passed compiled JS/CSS, health, WebSocket origin/key rejection, authenticated motion/stop, test map, backup integrity, restart, graceful shutdown, log key exclusion, recreation, busy and unknown status deferral, local digest update, manual rollback with compatible DB, failed candidate automatic rollback and bench command denial. Test images use the same source and distinct version labels, plus a deliberately incompatible status fixture. No GHCR traffic for release testing.|
|`docker stats --no-stream` during the preceding drill|Server-only snapshots **1.08% CPU / 36.15 MiB idle**, **13.92% / 36.78 MiB** during one simulated held drive. Client in separate cgroup; Docker CPU percent relative to a logical core. Point samples during concurrent tests, including startup effects; not sustained averages, limits or dedicated-server estimates.|
|Caddy test in `make docker-check`|Trusted HTTPS `/health`, operator WSS `/ws` and agent WSS `/robot` via private test root on `https://localhost:8443`. No TLS bypass. No real LAN, phone or Pi assertions.|
|Earlier clean clone `c518f44`: `HOST_PORT=18943 make docker-up`, `make status`, `make backup`, `make docker-down` using an isolated image tag|Healthy non-root UID/GID 1000:1000, read-only root and dropped capabilities. WebKit + Chromium 390×844 touch login, step and stop on published loopback port passed. Attempt via the internal port correctly received 403 for origin mismatch.|
|`make firmware` clean clone|Diagnostic Uno success, **280 / 2048 bytes RAM; 4754 / 32256 bytes flash**. No bootloader upload. Existing pin assignments unchanged.|
|Static checks|Actionlint 1.7.9, ShellCheck, systemd update unit verification, selected Ruff import/undefined-name checks and Git diff whitespace checks passed. Gitleaks and filename/network pattern review found no matching committed credentials, real network addresses, DB files or private logs. These checks are not a guarantee.|

Use [release recovery](deployment/04-backup-rollback.md). For a source-only local rollback, stop the stack, preserve compatible data and config, then `git switch --detach f6776a8`; restore `main` with `git switch main`. Previous versions lack newer deployment guard fields; keep update timer disabled. No hardware action is part of rollback.

Pending: actual server install and reboot, real DNS/firewall and authorized Safari test, hosted checks/registry after push approval, service timer on target, Pi OS, actual USB reset, switch continuity, target measurements and all electrical commissioning. No actuator approval.

## Historical checkpoints (superseded by M2.1 above)

M1 local checkpoint: `make sim` + `curl -fsS http://127.0.0.1:8000/health` → simulation v1. `.venv/bin/python -m pytest -q --tb=short` → 5 passed, WebKit skipped (runtime libraries). `docker compose config -q` passed. `docker compose up --build -d` denied Docker socket access. No deployment or physical tests.

## Motor-disabled M2 · 2026-12-19

M1 commit `0bad96d`; follow-up includes diagnostic bridge, compiled Uno, emulator, host release tooling and integration tests. [Commands](../README.md) · [server and rollback](server.md) · [Pi](robot.md) · [wire contract](../protocol/README.md).

|Local evidence|Observed|
|---|---|
|Clean staged export (`git checkout-index --all --prefix=.../`), `make sim` and `make bench` separately, GET `/health`|200, simulation then emulation, v1 idle. Both services stopped after checks. Emulator may retry once as its loopback server starts.|
|`PLAYWRIGHT_BROWSERS_PATH=/tmp/opencode make test` on clean export|26 passed in 24.31 s. This host used a temporary Playwright WebKit copy with Ubuntu ICU 74 and libxml2 in its private lib directory. Standard supported Linux hosts use `make test` after README browser install.|
|Browser checks|Chromium desktop 1280×844, Chromium and WebKit 390×844 touch emulation. Step/repeat, hold blur, Space, full/undo, marker save/reload. Not an iPhone.|
|Protocol and storage|Ownership, observer stop, stale tickets, command expiry, reconnect, deterministic slip and blockage, map validation, event fixture replay, duplicate IDs, write failure, restart, maintenance lock. HTTPS/WSS trusted and untrusted certificate checks on loopback with ephemeral IP SAN, not LAN or Caddy.|
|PTY → Python agent → authenticated WebSocket → Chromium|Synthetic 30/60 cm pair, open switch, invalid echo, bad frames, silence, replay, recovery, agent loss. Direct bench arm/motion rejected; simulation refuses robot sockets. No physical data.|
|`make firmware`|PlatformIO 6.2.0 diagnostic Uno success: **280 / 2048 B RAM, 4754 / 32256 B flash**. Native fake pins exercise the same C++ parser, pulse spacing, timeout and CRC. Fake drive review tests only; no physical motor state machine.|
|`docker compose config -q`, `shellcheck deploy/update.sh`, `systemd-analyze verify deploy/tierra-update.service deploy/tierra-update.timer`|Passed. Agent unit verification on development host reports missing `/opt/tierra/venv/bin/python` (Pi install pending). Docker build, CI, GHCR, rollback and timer operation unverified.|

### Previous backlog at M2

1. Docker-capable Linux: build/smoke, restore drill and test idle/active/unknown update paths with disposable data. Verify target CPU, DNS, private firewall, trusted WSS and real laptop/iPhone via [server](server.md). No automatic release installation before review.
2. Owner: [bench checklist](hardware/01-bench.md), revision photos, isolated manual diagnostic upload after authorization, USB reset, switch continuity/open and echo target logs, agent systemd reconnect. All physical results blank. Stop if markings differ.
3. Separately review actuation design, link authority and hardware watchdog. Complete [electrical](hardware/02-power.md) and [drive](hardware/03-drive.md) gates before powered testing. Fake deadlines are not measured shutdown bounds.
4. M3: per-load/surface timed calibration with holdouts, finite simulated pass and separately taught return, then transparent cycle statistics. M4: surveyed immutable polygons and collision-checked lanes. No physical replay or autonomous coverage.

Local rollback: stop native process with Ctrl-C; back up private data, inspect `git status`, then `git switch --detach 0bad96d` for simulator-only checkpoint. Return with `git switch main`. No pushes, firmware upload, hardware operation or deployment performed.
