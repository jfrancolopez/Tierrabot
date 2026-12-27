# Debian 13 · M2.8 installation rehearsal

Dedicated `tierrabot` amd64 VM, account `jfranco`, address `10.0.0.120`. Administrator procedure for a separately approved **empty-site** installation. Use the local reviewed M2.8 checkout for the host tools. The [pin](../../deploy/m27.pin) gives the M2.7 application commit, registry manifest digest and Docker image ID in that order. Check them against independent release evidence. Both routes need outbound access for the local Docker test build. Leave Docker and Compose installed as they are.

## Read-only review

On the VM, inspect the checkout, especially scripts executed through sudo. Select the full reviewed host commit. Keep the same Bash session for the commands below. Stop on any error, unexpected file, another service, missing backup or uncertain recovery access.

```bash
cd ~/Projects/Tierrabot
git status -sb
host=$(git rev-parse HEAD)
git show "$host:deploy/m27.pin"
bash deploy/release.sh preflight
python3 deploy/check_release.py
bash deploy/release.sh dry-run-pinned "$host"
sudo env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin /bin/bash deploy/install-debian.sh preflight
sudo nft list ruleset
```

Check the system Docker socket, service boot policy, disk space, listeners, firewall, timers, accounts and ownership. The privileged inventory exits before staging, locking, pulling or creating accounts. An inaccessible directory in the ordinary preflight is an outstanding check. Preserve any existing data, including preview data and private credentials. This procedure initializes a separate site. It does not import or replace a preview. Release control, confirm idle/disarmed, close clients and retire the preview separately before installation. No public listeners or hardware.

## Install once, after approval

Compare the dry-run archive SHA-256 to the reviewed **host** archive and the printed runtime identity to the pin. Use the exact values for this snapshot:

```bash
read -rp 'Reviewed host archive SHA256: ' sum
bash deploy/release.sh install-pinned "$host" "$sum"
```

This command takes the installation lock, repeats inventory, verifies the archive, pulls only the Linux amd64 digest and checks its labels, command, working directory, version and ID. Mandatory isolated tests include WebKit. The installer creates a non-login service account, root-owned `/opt/tierrabot` and `/srv/tierrabot/config/{server.env,release}`. Only `/srv/tierrabot/data` is mounted writable for SQLite and the distinct `operator` and `robot` keys. Keep the first backup, matching host tar and cached image. No boot-time build or pull. Docker `unless-stopped` starts the container when the engine starts unless explicitly stopped.

If GHCR access fails, stop and inspect the stage and site. Never retry over partial state. For a **fresh** source installation follow [the source guide](02-linux-server.md) with `bash deploy/release.sh dry-run "$host"` then `bash deploy/release.sh install "$host" "$sum"` after review. It builds locally and reports the host revision. The pinned updater requires a GHCR-backed installation.

## Acceptance and backups

```bash
cd /opt/tierrabot
sudo docker compose ps
curl --noproxy '*' -fsS http://127.0.0.1:8000/health
sudo python3 deploy/postcheck.py 41957a35365649e26476d05b21639c8bfa39133e
sudo make backup
```

For a source build or later release substitute the reviewed running revision. Require healthy simulation, idle true, armed/moving/maintenance/actuation false, loopback 8000 only, nonzero service UID/GID, saved maps and fresh observer authentication. Installer checks restart, key continuity, SQLite integrity and a backup. Recheck after a supervised reboot and rehearse restore independently. Store verified SQLite snapshots, keys, configuration, host archive and CA material encrypted off-host. Keep the robot key private. Follow [private login](02-linux-server.md#login-and-acceptance).

## Future compatible image update or rollback

Use only after an isolated rehearsal with matching host tools, known compatible database and reviewed successful CI. Close all clients, isolate access, disable any updater timer, require idle and take a separate verified backup before **either** operation. Never enable the checkout timer here. From `/opt/tierrabot`:

```bash
sudo make backup
read -rp 'Reviewed new application commit: ' next
read -rp 'Verified new manifest digest including sha256: ' digest
sudo env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin /bin/bash deploy/update.sh pinned "$next" "$digest"
```

An update keeps the prior image cached and records its digest, release identity and database under `/srv/tierrabot/backups`. The candidate starts under maintenance. Failed startup triggers a restore attempt. Exit 75 means deferred; investigate any remaining lock before retrying. On failure keep access isolated, inspect health and records, and never blindly clear maintenance. For a separately approved reversal of a successful update, **later edits will be displaced**:

```bash
sudo make backup
sudo env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin /bin/bash deploy/update.sh rollback
```

Verify the restored revision, health, permissions, application libraries and fresh login before reopening access. For an interrupted update, incompatible host changes or unavailable health use [offline recovery](04-backup-rollback.md). To back out the first installation after confirming idle, stop Caddy if enabled and run `sudo docker compose down` without deleting any files.

## Private network and phone

Only after loopback acceptance and separate network approval, follow [Caddy, local DNS and iPhone trust](03-network-access.md). Local A record `tierrabot.ladomum.com` → `10.0.0.120`; no public records or port forwarding. The included [Caddyfile](../../deploy/Caddyfile) uses internal TLS; bind only that LAN address on 443, proxy to loopback 8000 and match the exact HTTPS Origin. Verify denied guest, cellular and direct port access. Transfer only the fingerprint-verified public CA certificate. In Safari open `https://tierrabot.ladomum.com/drive`, verify authenticated WSS, then Share → Add to Home Screen. Test locking, Wi-Fi interruption and observer STOP on the physical device in simulation.

Retrieve the private synthetic review from a trusted SSH client without opening a new listener:

```sh
scp jfranco@10.0.0.120:Projects/Tierrabot/.local/m27/operator-review.html .
```
