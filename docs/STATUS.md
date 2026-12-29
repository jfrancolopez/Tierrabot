# Progress

## M2.8.1 · installation retry

Administrator report: VM 120 snapshot `pre-tierrabot-m28` exists. On Docker 29.10.2/containerd the M2.8 attempt passed 131 tests in 179.71 s, then compared a manifest ID to a configuration digest and stopped before account creation. Preview stopped, no deployment initialized. Preserve both interrupted artifacts. [Retry, diagnostics and recovery](deployment/06-debian-release.md).

Local validation: Buildx 0.39.1 returned the real 2,410-byte M2.7 GHCR manifest at the unchanged digest. The verified descriptor names the pinned 8,053-byte configuration. Native build and all 131 application tests passed in 172.33 s with both engines required. Fourteen host tests passed using simulated Docker, real SQLite and the public raw manifest fixture. Covered classic and containerd IDs, rejection before test build, source staging, failed upgrade recovery and offline rollback. Production Compose policy rejected 12 unsafe changes. Diagnostic build passed without upload. Local Docker targets denied socket access. Hosted Check now includes both store fixtures; no push or new hosted run.

Next: administrator preflight and retry, actual runtime identity, observer login, persistence, restart, reboot and isolated backup/restore validation. Keep simulation loopback-only. No changes to staging artifacts, network or hardware.

## M2.8 · local preparation

Hosted Check and Publish passed for M2.7, including Docker tests, integration, diagnostic build and SHA publication. Anonymous registry verification matched the SHA tag, main and digest manifest; hashed the configuration blob, checked size, Linux amd64, revision, version environment and Uvicorn command. [Immutable identities](../deploy/m27.pin). No local image pull or runtime verification.

Combined local regression with deployment changes: **139 passed + 9 subtests in 178.06 s**. Operator review: 688,639 bytes, SHA-256 `f3bf109708528718a59ce17f2c4c85889c1d1746a2b95a82438e75a2cdbacb1a`.

M2.7 published to GitHub main at `41957a35365649e26476d05b21639c8bfa39133e` after review of six commits. Fresh pre-push build and native regression: 137 tests and 9 subtests passed in 176.84 s, including both engines. Diagnostic firmware compiled; no upload. [Hosted workflow](https://github.com/jfrancolopez/Tierrabot/actions/runs/52150487464). The loopback preview previously passed the idle replacement, data, key, observer and asset checks. The ignored `.local/m27/operator-review.html` contains eight embedded synthetic views, including 1600 × 1000 desktop Studio. WebKit and Chromium decoded all eight offline.

[Debian rehearsal](deployment/06-debian-release.md): eight unprivileged deployment tests passed, including fake Docker with real SQLite, corrupt rollback rejection, automatic recovery, explicit rollback, source drift and mutable pin rejection. Compose policy rejected 12 unsafe settings. Ordinary preflight found inaccessible secrets and Docker inventory; local Docker targets denied socket access. Next: administrator review, disposable real Docker rehearsal, first-install approval, restart/restore, LAN isolation, CA trust and physical phone acceptance. No production or hardware change.

## M2.7

Final native run: **137 passed + 9 subtests in 176.13 s**. Removed an extra desktop margin that caused 8 px of scrolling at 1366 × 768 in Step mode. The ignored `.local/m27/report.html` contains 131 application results and 72 images including 24 M2.6 comparisons. Both engines decoded the entire report offline. Six host updater tests passed separately within the combined total. Vite/TypeScript, diagnostic compilation, production policy validation, Ruff F/I and Prettier passed. The local Docker socket denied both Docker targets; leave those and M2.7 hosted publication open. Next: idle private preview check and device acceptance.

Three consecutive two-engine loss runs passed. Added simulated 47 px top / 34 px bottom portrait and 47 px side / 21 px bottom landscape insets. The portrait Step layout previously put the last 8 px of quick actions behind STOP. Reduced Step pad height and gated the next manual press on cancellation acknowledgement plus fresh telemetry, preserving the server generation check. Twelve focused mobile checks passed in an isolated rebuild. Next: verify final assets and the idle preview.

Early integrated run: one Chromium delayed-link failure. The browser fixture could deliver fresh frames ahead of earlier artificially delayed frames. The fixture now maintains WebSocket ordering; Drive installs the keyboard handlers synchronously with control state. Next: repeat the two-engine loss tests and run the entire suite again.

Studio now has a nine-step optional guide, a new 33 m² example, map selection and redo, live mission progress and Teach suggestions. Stricter checks found clipped labels in narrow Studio panels and duplicate event pins. Both fixes are in the current tree. Rejected inputs now return sequence numbers to release pending client slots; a real disposable server restart and 34 successive rejection checks passed. Next: final joint regression with regenerated assets.

Release preparation: verified the M2.6 GHCR manifest and configuration by digest, compared platform, command and revision. Six isolated updater/image tests and twelve unsafe Compose rejections passed. Preflight still requires administrator Docker inspection. Next: local daemon image-ID verification and staging only after separate approval.

Baseline `1e446a5` published successfully by Actions 52039947876. Captured 24 reference screens using isolated servers and two engines. Drive before: 65,513 B JS and 2,519 B CSS gzip. Initial controller and recovery checks: 28 operator/web/gallery checks and a later 7-test mobile run passed. Includes delayed observer STOP, lost telemetry, rotation, lock simulation, per-device controls and launch icons. Next: stricter geometry checks, Studio workflows, release verification and full regression.

## M2.6

Final native run at `fcd1127`: **123 tests + 9 subtests passed in 137.88 s**. The local HTML report covers the 118 application tests (zero skips, 22 embedded images); five deployment tests are outside `tests/conftest.py`. Verified the renewal probe independently against a temporary server, including 110 renewals, STOP, save and reload. TypeScript/Vite, Ruff imports and undefined symbols, Prettier, diagnostic firmware compilation, production policy checks and archive dry-run passed. See [measurements](m26.md).

Temporary preview `fcd1127-preview` on loopback port 18000: idle and no established clients before replacement, maintenance held for the snapshot and shutdown. Rollback copy retained privately. Verified SQLite integrity and table contents, both credentials, authenticated observer, route responses, built assets and idle/disarmed/stationary simulation with actuation disabled. No production or hardware change.

Open gates: Docker socket access denied for both Docker targets. Confirm the hosted check including actual registry pulls and rollback after authorized publication; obtain job logs for exact attribution. Administrator inventory, permanent installation, reboot and restore tests remain outstanding. Physical operator, network, geometry and soil validation remain separate.

Application suite: 118 passed in 133.40 s with both browser engines mandatory. A screenshot showed fixed STOP covering part of the sticky map footer at laptop height; adjusted the map panel's scroll bounds. Live area on replan now uses actual cell history; alternative-route swaths distinguish demonstrated missed cells from uncertain reach. Next: combined host and application regression, release dry-run and private preview.

Update validation now includes a fifth test exercising registry GETs and validating retrieved digests and sizes, plus two real loopback server tests of lease, pause, manual motion and connected fake-agent maintenance gating. All seven passed without Docker. Cleanup preserves the first failure. Next: hosted Docker run after publication approval.

Both desktop browser journeys completed two missions with synthetic hills and verified CSV download. Eight bench tests passed using PTY and fake agents; a static range triggers an advisory, never a physical fault diagnosis. Twelve observer STOP cycles under planning and execution had zero failed acknowledgements. Next: run the integrated suite after viewport and payload safeguards.

Terrain and placement: 32 tests passed, including 12 corner/profile combinations, eight recorded randomized seeds and a 15-mission soak. Reproduced the supplied benchmark with 0.25 m offset. New geometry calculations run in the bounded worker. Next: browser terrain and design workflows and synthetic fault indicators.

Operator matrix: both engines at seven requested sizes plus handoff tests passed in a 33-test native subset. Initial desktop step assertions raced the previous hold cancellation; wait for acknowledged cancellation. Use `TIERRA_QA=1` with pytest to write the local, embedded-image HTML report. Next: synthetic terrain, design comparison and repeated mission journeys.

Update gate: four nonprivileged updater tests passed (real Bash/SQLite, simulated process responses). Hosted job metadata confirmed `afe9480`; logs returned 403. A missing repository digest reproduces the early exit. The read-only loopback registry, explicit probe barrier and post-start identity checks await Docker CI. Next: operator matrix and simulation analysis.

## M2.4 / M2.5

**Current temporary preview:** `164c1b9-preview` in tmux `tierra-m25-routes`, loopback only on port 18000. Verified idle, disarmed, stationary simulation, no clients before replacement, private rollback copy, unchanged keys, SQLite integrity and equality of all previous tables. Authenticated observer checks: Studio planning disabled in Chromium; WebKit Drive loaded without Studio assets. Health remained idle with actuation false. No production install.

Rollback while temporary storage survives: isolate access, release, close clients, verify health and zero connections, save a fresh private database snapshot. Stop only `tierra-m25-routes` with Ctrl-C. Restart the retained sibling `8030520-preview` from its own directory with the same private dependency path and sibling `preview` data directory, loopback origin, port 18000, `MODE=simulation`, `TIERRA_VERSION=8030520-preview` and the uvicorn options below. The new revision's private `rollback/` holds a second copy of the old code, keys and consistent database. Preserve newer data before any offline restore.

Reviewed-archive dry-run succeeded for `164c1b9187fd6e753dca97e3ede1b30b4c1257d2` (SHA256 `e4b51cc63069818a0698540259db67ac6d65f97092500625263e6d3cbe4b9b7d`); moving branch name rejected. Independent administrator review is still required. The earlier `8030520` snapshot predates the shared Compose validator and is no longer a candidate for the current release wrapper.

Regression: **66 passed in 57.02 s** with WebKit required. TypeScript/Vite, Prettier and targeted Ruff checks passed. Main JS 65.56 kB gzip; lazy Studio 9.37 kB JS + 0.68 kB CSS gzip. Diagnostic compile only: 280 B RAM / 4,754 B flash. Debian preflight and shell syntax passed; the production Compose policy accepted the template and rejected 12 unsafe variants. Both `make docker-test` and `make docker-check` remain blocked by Docker socket permission. Next: archive dry-run and preview verification; administrator inventory, installation, reboot, restore and real iPhone tests stay open.

Bucket follow-up: the 5× station round-trip test verifies every automatic checkpoint against its exact filling crossing within 0.1 µm in the mathematical model. Recorded repeat results for 1, 5 and 10 passes in [coverage](coverage.md). Next: full regression and operator verification with disposable scenarios.

Studio route gallery: TypeScript/Vite build and both coverage browser tests passed. Initial assertions looked inside the collapsed comparison after selection; tests now reopen it before inspecting the selected row. Chromium desktop and 390 px touch WebKit ran route #3, preview, pause, bucket replacement, resume and STOP. Local synthetic screenshots: `.local/m23/chromium-routes.png` and `.local/m23/webkit-routes.png`. Next: full suite, Debian policy checks and guarded preview refresh.

Candidate selection follow-up: 17 geometry and mission tests passed, including detours around drawn exclusions, blocked stations, exact selected swath and old-token rejection. Next: compare and run a lower-ranked route in Chromium and WebKit.

**Previous temporary preview:** `8030520-preview` in `tierra-m25-preview`, loopback `127.0.0.1:18000` only. Verified simulation, idle, disarmed, stationary and no established connections before cutover. A private rollback copy includes the previous source, keys and consistent database. Verified integrity, matching rows in every pre-existing table, unchanged credentials, mission draft, four routes and manifest. Authenticated observer checks passed on WebKit Drive (no Studio download) and Chromium Studio (planning disabled for observer). No production change.

Temporary rollback: while both temporary runtimes survive, isolate access, release, close clients, verify idle and zero connections and back up current data. Stop only the new tmux session with Ctrl-C. Run the prior `6376778-preview` directory with its original sibling `lib` and `preview` paths, simulation mode, loopback origin and port as below, setting `TIERRA_VERSION=6376778-preview`. Preserve the new database; the older code ignores `missions`. The new version's `rollback/` contains the pre-cutover snapshot for offline recovery only.

Final confirmation workflow: **64 passed in 51.95 s**, required WebKit and Chromium with private native dependencies. TypeScript/Vite, Prettier, Ruff F/I passed. Broader Ruff defaults flag style conventions including `dict()` usage. Main JS 65.55 kB gzip; lazy Studio 8.96 kB JS and 0.56 kB CSS gzip. [Measurements, ten-step guide and next operator tests](coverage.md). Disposable screenshots kept outside Git in `.local/m23/` (comparison, bucket, drive, landscape, Settings and Diagnostics).

Release candidate `8030520da5a5328a007bd4c3bb0f98dc93d0bb1f` passed unprivileged archive dry-run; `main` as a moving reference was rejected. Archive SHA256 `624972f649c4a7ef5e88f4b391cefe2b83e5ad06207f102f54ac58e0a41d4e6a`. Review independently. Next: administrator Docker tests, inventory, first install, reboot and recovery, then separately approved private HTTPS and real device trials. No privileged commands, network changes, push or physical trials.

Studio coverage: TypeScript/Vite build and 64 native tests passed with Chromium and WebKit, including draft import, prior cuts, STOP while Ready and bucket replacement. The first browser assertion expected “Stopped”; the actual interrupted mission correctly reported “Interrupted”. Recheck after changing motion confirmations to keep heartbeats live. The first dry-run at `0ef2559` validated Compose without daemon access. Next: final release dry-run, private preview checks and operator review.

First slice: 10 geometry tests passed with Shapely 2.1.2, including concavity, disconnected passages, multiple piers and complete swept-envelope checks. Three initial corner fixtures used oblique headings incompatible with the configured placement margin; corrected to cardinal headings without relaxing validation. Next: test mission execution, loss of authority and deployment preflight. Docker API still permission denied, isolated diagnostic firmware build passed.

Second slice: 9 mission and simulator tests passed. Exercised verified station return, repeated bucket replacement, execution confirmation, pause, STOP, loss of lease, disconnect, plan invalidation and draft-only reload. Next: Studio browser workflow and full regression.

M2.4: read-only Debian preflight, Bash syntax, Compose limits and postcheck static validation passed. Docker inspection and protected secrets directory require administrator review. No privileged install or LAN changes. Next: dry-run the final selected release, then administrator inventory and operator-controlled acceptance.

## M2.3 · simulation engine

**Temporary preview updated** after operator release: `6376778-preview` in tmux `tierra-m23-preview`, bound only to `127.0.0.1:18000`. Checked previous simulation idle/disarmed/stationary with no clients. Saved private code and SQLite rollback copy, reused existing storage, verified both keys unchanged, SQLite integrity and inclusion of every previous map and event. New `/health` idle, disarmed, no movement or actuation. Authenticated read-only browser smoke: WebKit `/drive` and `/diagnostics`, Chromium `/studio` and `/settings`, STOP visible on each. No production deployment. Next: operator acceptance using [Drive and Studio](drive-studio.md), then independent network, iPhone and [physical bench](hardware/04-first-telemetry.md) gates.

Preview rollback while tmpfs survives: release, close clients, verify idle and preserve a fresh snapshot. Stop only `tierra-m23-preview` with Ctrl-C. The previous application remains in the original temporary preview checkout; the versioned `6376778-preview/rollback` directory holds a second source copy and the pre-upgrade database. Restart the original checkout with its existing `preview` data, `MODE=simulation`, `ORIGIN=http://127.0.0.1:18000`, `PYTHONPATH=$PWD/lib`, `TIERRA_VERSION=dfd3a35-preview` and `python3 -m uvicorn apps.server.main:app --host 127.0.0.1 --port 18000 --ws-max-size 32768`. Old code ignores the new tables. Restore the snapshot only after preserving current data offline. Never commit the temporary directory.

Additive SQLite scenario/profile tables; legacy map revisions remain annotation documents. `pytest` simulator, scenario, fake interlock and bench suites: **39 passed** with private dependencies, Chromium and native fake pins. Docker API still denied, `pio` absent. Next: exercise the split clients and real-time telemetry.

Drive and Studio build passed TypeScript/Vite. Chromium and WebKit exercised mobile controls, desktop Chromium exercised keyboard and scenario/profile editing. Temporary Debian libraries loaded privately, no changes to system packages. Next: full regression, bench loss tests, sizing, preview safety check.

**47 passed in 34.99 s** with `REQUIRE_WEBKIT=1 python3 -m pytest -q --tb=short`. Isolated Python 3.13, locked test wheels, compiled Vite assets, extracted Debian g++ 14, Playwright browsers and private shared libraries. Skipped Playwright's system library inventory for the private WebKit library directory; actual WebKit portrait and landscape tests ran. Includes read-only rejection, physical/synthetic mode isolation, PTY timeout/replug and observer lease tests. `make firmware` subsequently **passed** with isolated PlatformIO 6.2.0 (280 B RAM, 4754 B flash). No upload, no pin changes. Compose config and selected Ruff checks passed. Docker build, restart and real Safari/Pi verification remain open.

**Disposable loopback measurement** on the VM, Chromium touch viewport, one client, cold page navigation through automated key entry to Take control visible: 165 ms. One 4.2 s held W after arm: 85 acknowledgements including renewals, browser send-to-message p95 1.2 ms; steady telemetry mean 547 bytes JSON per frame, 9.89 Hz (excludes initial configuration); requestAnimationFrame 60.0 Hz, p95 interval 16.7 ms. Uvicorn `/proc` user + system ticks over the hold: 2.14% of one core, end RSS 54,652 KiB. Vite gzip report: entry JS 65.42 kB, CSS 2.47 kB, Studio chunk 4.08 kB and optional map 1.96 kB. No proxy, network, physical touch, display paint or sustained-load inference. Repeat under real Wi-Fi and concurrent clients; target p95 ACK <100 ms.

## M2.2 · 2026-12-25 · Debian simulator preview verified

**First open gate: [administrator installation](deployment/02-linux-server.md).** Production was not started. VM `tierrabot`, jfranco (1000, sudo, no Docker group), Debian 13.8 amd64, 4 CPUs, 3.8 GiB RAM (3.0 available initially), 55 GiB free on 60 GiB root. `ens18` 10.0.0.120 via 10.0.0.1. QEMU agent active. Hypervisor, routing policies and laptop reachability not inspected. Clean `main` = local `origin/main` at `dfd3a35` on entry, `git fsck --no-dangling` clean. No Git remote change.

|Scope|Observed here|
|---|---|
|Inventory|Initially only SSH on TCP 22 IPv4/IPv6 and a local editor listener; DHCP and local time sync UDP. No listener on 80/443/8000. Caddy absent, nginx/Apache and firewall units inactive. `nft` denied; actual rules and container inventory require administrator review. Canonical name gave no `getent` answer.|
|Storage|No checkout `.env` or `data`. `/opt/tierrabot` empty jfranco 775; `/srv/tierrabot` root 775, empty data/backups/config root 775, secrets root 700 inaccessible. No `tierra-server` account. Production paths untouched.|
|`make doctor`, Compose|Docker CE package/client 29.10.2, active enabled service, buildx 0.39.1, Compose 5.8.1. Socket root:docker 660. `docker version` server portion, `docker ps`, `make docker-test` and `make docker-check` denied. `docker compose config -q` passed. Uninitialized default UID 0 unsuitable. Disposable production template with nonzero IDs passed installer checks; wildcard rejected. Bash syntax, ShellCheck 0.10 and archive hash verified. Privileged script unexecuted.|
|Native fallback|Host lacks uv, Node/npm, g++, PlatformIO, venv and web dependencies; `make firmware` blocked. Used private temporary Git export, Python 3.13 with locked wheels, Node 24.11.1/npm 11.6.2, Playwright Chromium and extracted Debian libraries. No system installs. `npm ci`, TypeScript and Vite passed. **24 passed** (`test_sim`, `test_interlock`, `test_bench` excluding native firmware and PTY dashboard), then **3 passed** (Chromium desktop, 390×844 touch, PTY dashboard). WebKit and C++ harness unrun.|
|Behavior|Origin/key rejection, lease contention, observer stop, heartbeat expiry, reconnect, keyboard, touch step, hold cancellation, marker and map reload, event faults, simulated diagnostics and TLS tested. Separate online `snapshot()` drill restored the earlier map after process restart with displaced database retained. `deploy/backup.py` with absolute test mount and linked backups passed integrity and row check. Container restart and image rollback pending.|
|Preview|Temporary tmux `tierra-m22-preview`, `127.0.0.1:18000` only, version `dfd3a35-preview`. `/health` idle, simulation, disarmed, stationary, actuation false. Private keys 0600, data 0700. Authenticated Chromium touch viewport and installer observer probe (adapted port/path) passed. Disposable tmpfs; no boot persistence. After release stop with `tmux send-keys -t tierra-m22-preview C-c`.|
|HTTPS|Debian Caddy 2.6.2 extracted privately. `adapt` showed reserved IPv4:443 for proposed site. Temporary localhost:18443 with admin and trust installation disabled passed verified HTTPS health, security header and authenticated simulator WSS via temporary CA. Proxy stopped. No LAN, physical Safari or phone result.|

Next: review privileged inventory, install and verify restart/backup, complete disposable Docker drill and supervised boot test. Then [private DNS, filtering, trust and physical iPhone acceptance](deployment/03-network-access.md). Keep updates disabled. No push, hardware or Proxmox changes.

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
