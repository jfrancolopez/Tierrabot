# 4 · Backup, updates and recovery

Run on the dedicated Linux server in `/opt/tierrabot`. Examples use the default `data/` mount; substitute any custom `DATA_DIR` in manual commands. Preserve `.env`, private keys and Caddy trust material separately in encrypted, access-controlled backups. Never commit them. No diagnostic history is persisted; SQLite stores simulated events and maps.

## Consistent backup

```sh
sudo make backup
sudo git rev-parse HEAD
sudo docker inspect -f '{{.Image}}' "$(sudo docker compose ps -q server)"
```

Record revision, image identity and the printed unique `backups/manual-…/simulation.db` together. Require `Integrity OK` before continuing. No database yet on bench-only installations is expected. The backup opens SQLite read-only and uses its backup API; do not copy a live database file. Copy the snapshot off-host securely. Rehearse `make docker-check` on a trusted development machine.

## Manual source build

Announce downtime. Stop simulation, disarm and release; stop the Pi agent if connected. Check `/health` locally: require idle true, maintenance false, armed/moving/actuation all false. Unknown means defer. Disable any update timer first. From a clean reviewed checkout, after backup:

```sh
sudo make docker-down
sudo git pull --ff-only
sudo make docker-up
sudo make status
sudo make logs
```

Confirm correct mode, displayed revision, login, maps and disarmed state. On failure stop and use the offline recovery below. Never automatically resume a mission.

## Opt-in GHCR pull timer

**Only after a successful hosted release and target-host drill.** The hosted build targets amd64. Only trusted main pushes publish. Review the SHA, digest and unit files. Keep checkout, `.env`, scripts and `backups/` root-controlled; never have a root timer run user-editable code. Use `sudo docker login ghcr.io` with read-only credentials if necessary. Recheck idle, back up, then bootstrap:

```sh
read -rp 'Reviewed ghcr.io/jfrancolopez/tierrabot@sha256:… : ' IMAGE
sudo docker pull "$IMAGE"
sudo docker image inspect "$IMAGE" --format '{{index .Config.Labels "org.opencontainers.image.revision"}}'
sudo env TIERRA_IMAGE="$IMAGE" docker compose up -d --no-build --pull never --wait
sudo install -d -m700 backups
printf '%s\n' "$IMAGE" | sudo tee backups/current.digest
sudo install -m644 deploy/tierra-update.service deploy/tierra-update.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tierra-update.timer
sudo systemctl list-timers tierra-update.timer
```

Require matching revision and health before enabling. `sudo journalctl -u tierra-update -n 40` shows checks. Timer pulls `:main` about hourly, resolves a digest, takes an exclusive job lock, blocks new authority via `data/maintenance`, requires explicit idle status and no actuation capability, and snapshots SQLite before replacement. Active service, connected agent, missing health or old status schema defer. Pull failure leaves the current service running. Bad health after replacement triggers prior digest and snapshot restore. Keep the preceding image cached. A leftover maintenance file requires investigation; verify compatible data and measured safe state before removing it. Keep host scripts separately reviewed. Never update firmware or Pi automatically.

For normal managed recreation (including intentional mode changes), pause the timer and use `sudo env TIERRA_IMAGE="$(sudo cat backups/current.digest)" docker compose up -d --no-build --pull never --wait`. Do not run a local build over the managed image.

## Roll back

Stop the timer, confirm the service job has finished, release all clients and preserve current data. Previous snapshot replaces current map/event state. The script archives displaced files below `backups/pre-restore-*`.

```sh
sudo systemctl disable --now tierra-update.timer
sudo systemctl is-active tierra-update.service
sudo cat backups/previous.digest
sudo bash deploy/update.sh rollback
sudo make status
```

Require the service job inactive before rollback. Verify dashboard revision and saved map. Keep timer disabled until failure is resolved. If health is unknown or files missing, do the offline procedure.

## Offline recovery with a manual snapshot

Isolate access, confirm equipment disconnected and timer inactive. Use a matching reviewed source revision and snapshot. Check each command; stop on error. Replace port if needed.

```sh
read -rp 'Saved manual snapshot path: ' SNAP
read -rp 'Recorded Git revision: ' REV
sudo sqlite3 -readonly "$SNAP" 'pragma integrity_check;'
sudo docker compose down
sudo git switch --detach "$REV"
OLD=$(sudo mktemp -d backups/displaced-XXXXXXXX)
sudo bash -c 'for f in data/simulation.db{,-wal,-shm,-journal}; do if test -f "$f"; then mv "$f" "$1/"; fi; done' _ "$OLD"
sudo install -m600 -o tierra-server -g tierra-server "$SNAP" data/simulation.db
sudo make docker-up
curl -fsS http://127.0.0.1:8000/health
```

Require `ok` before stopping, then health and login with the previous map. For a cached managed digest use the managed recreation command with that specific reviewed digest instead of rebuilding. Return to `main` with `sudo git switch main` only after approving a compatible update.
