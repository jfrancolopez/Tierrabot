# 4 · Backup, updates and recovery

For the pinned Debian snapshot use the [digest update and rollback commands](06-debian-release.md#future-compatible-image-update-or-rollback). The checkout timer below is incompatible with that installation.

Run from `/opt/tierrabot`. The Debian installation is a reviewed archive with no `.git`. `deploy/backup.py` reads the absolute bind source from Compose. `backups/` is a link to root-only `/srv/tierrabot/backups`. Preserve `/srv/tierrabot/config/server.env`, both private keys and Caddy trust material separately in encrypted backups. Never commit them. SQLite stores simulated events and maps.

## Consistent backup

Include `config/release` with encrypted configuration backups. The SQLite snapshot now also covers scenarios, robot profiles and mission definitions. Verify all three libraries after a restore; expect no running mission. Before a cross-version rollback preserve the current release record and restore the matching archived configuration and record. `postcheck.py` compares the running image against that record.

```sh
sudo make backup
sudo docker inspect -f '{{.Image}} {{index .Config.Labels "org.opencontainers.image.revision"}}' "$(sudo docker compose ps -q server)"
```

Record revision, image identity and the printed unique `backups/manual-…/simulation.db` together. Require `Integrity OK` before continuing. No database yet on bench-only installations is expected. The backup opens SQLite read-only and uses its backup API; do not copy a live database file. Copy the snapshot off-host securely. Rehearse `make docker-check` on a trusted development machine.

## Debian offline rollback

For the first install with no previous service, release control, confirm idle and `sudo docker compose down`. Keep all data, configuration, backups and cached images. Stop Caddy too if enabled. For a database rollback select a known matching snapshot and cached image ID from above. Isolate access, disable the timer if installed and confirm its job is inactive. Check `/health`: require idle true and maintenance, armed, moving and actuation false. Unknown status requires manual investigation. Stop on errors. Never restore a database over a running server.

The following database-only restore assumes the matching release record and `server.env` are already installed. For a previous pinned release use the [offline rollback command](06-debian-release.md#future-compatible-image-update-or-rollback) instead. Preserve the immutable reference: retagging a digest would break the pinned updater. Compare local IDs within the same store.

```bash
(
  set -euo pipefail
  cd /opt/tierrabot
  read -rp 'Manual backup directory name (manual-...): ' name
  [[ $name =~ ^manual-[A-Za-z0-9_-]+$ ]]
  snap=/srv/tierrabot/backups/$name/simulation.db
  read -rp 'Matching cached image ID (sha256:...): ' image
  [[ $image =~ ^sha256:[a-f0-9]{64}$ ]]
  test "$(sudo tail -1 /srv/tierrabot/config/release)" = "$image"
  rev=$(sudo head -1 /srv/tierrabot/config/release)
  sudo python3 deploy/postcheck.py "$rev"
  ref=$(sudo sed -n 's/^TIERRA_IMAGE=//p' /srv/tierrabot/config/server.env)
  test "$(sudo docker image inspect -f '{{.Id}}' "$ref")" = "$image"
  [[ $(sudo sqlite3 -readonly "$snap" 'pragma integrity_check;') == ok ]]
  read -rp 'Verified revision, isolation, inactive timer and idle state? Type restore: ' ok
  [[ $ok == restore ]]
  sudo docker compose down
  old=$(sudo mktemp -d /srv/tierrabot/backups/displaced-XXXXXXXX)
  sudo cp -p /srv/tierrabot/config/server.env "$old/"
  sudo bash -ec 'for f in /srv/tierrabot/data/simulation.db{,-wal,-shm,-journal}; do
    if test -f "$f"; then mv "$f" "$1/"; fi
  done' _ "$old"
  sudo install -m600 -o tierra-server -g tierra-server "$snap" /srv/tierrabot/data/simulation.db
  sudo docker compose up -d --no-build --pull never --wait
  test "$(sudo docker inspect -f '{{.Image}}' "$(sudo docker compose ps -q server)")" = "$image"
  sudo python3 deploy/postcheck.py "$rev"
  curl -fsS http://127.0.0.1:8000/health
)
```

Require matching version, disarmed simulation, fresh authentication and saved map reload before reopening access. Keep displaced files for recovery. This assumes compatible host configuration; if a future release changes it, restore that release's reviewed configuration too. Never rebuild a restore tag. Keep the image cached and verify off-host backup recovery independently.

## Other installations only · Git checkout

The remaining procedures assume an administrator-owned Git clone and default `./data` layout. **Do not run them on the M2.2 snapshot.**

### Manual source build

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
