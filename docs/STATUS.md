# Progress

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

## Ordered backlog / first incomplete gates

1. Docker-capable Linux: build/smoke, restore drill and test idle/active/unknown update paths with disposable data. Verify target CPU, DNS, private firewall, trusted WSS and real laptop/iPhone via [server](server.md). No automatic release installation before review.
2. Owner: [bench checklist](hardware/01-bench.md), revision photos, isolated manual diagnostic upload after authorization, USB reset, switch continuity/open and echo target logs, agent systemd reconnect. All physical results blank. Stop if markings differ.
3. Separately review actuation design, link authority and hardware watchdog. Complete [electrical](hardware/02-power.md) and [drive](hardware/03-drive.md) gates before powered testing. Fake deadlines are not measured shutdown bounds.
4. M3: per-load/surface timed calibration with holdouts, finite simulated pass and separately taught return, then transparent cycle statistics. M4: surveyed immutable polygons and collision-checked lanes. No physical replay or autonomous coverage.

Local rollback: stop native process with Ctrl-C; back up private data, inspect `git status`, then `git switch --detach 0bad96d` for simulator-only checkpoint. Return with `git switch main`. No pushes, firmware upload, hardware operation or deployment performed.
