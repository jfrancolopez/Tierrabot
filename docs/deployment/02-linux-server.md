# 2 · Debian 13 dedicated simulator

VM 120, `tierrabot`, amd64. Docker CE, Compose and buildx are already installed. Keep Docker administration behind sudo. Never run the editor as root. No Docker group change, socket permission change, new repository, firmware or firewall change is needed.

## First installation · operator on the VM

Stop any preview after releasing control. Inspect the [installer](../../deploy/install-debian.sh) and privileged inventory locally. Confirm no conflicting containers, timers, proxy or host rules, Docker uses the local system socket and storage is empty. If anything differs, stop. **This is for the empty site only.** No data migration: `./data` remains development-only. A populated site needs an offline backup, integrity check, tested restore and separate migration review before changing paths.

```bash
cd ~/Projects/Tierrabot
git status -sb
less deploy/install-debian.sh
sudo docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
sudo nft list ruleset
sudo ss -lntup
sudo systemctl is-active tierra-update.timer tierra-update.service
```

Expect inactive timer/service. After review, run the following in Bash. The archive is generated as the SSH user. The script checks its SHA-256 before extraction; it only accepts the reviewed `dfd3a35` snapshot. No Git credentials or working tree files enter the production image. The installer itself is a local change and must be reviewed separately.

```bash
(
  set -euo pipefail
  cd ~/Projects/Tierrabot
  sudo -v
  git archive --format=tar dfd3a352802bd9727b8b6b2546ee61c3a12c50a2 |
    sudo -n env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin \
      /bin/bash "$PWD/deploy/install-debian.sh"
)
```

First build requires outbound dependency downloads. The installer runs the Docker test stage (including mandatory WebKit), builds the server, creates `tierra-server` without login, installs a root-owned source snapshot in `/opt/tierrabot` and uses a separate Compose project `tierrabot-prod`. `/srv/tierrabot/config/server.env` (0600, linked as `.env`) pins the image, revision, UID/GID, simulation, exact Origin and `/srv/tierrabot/data`. Only that 0700 directory is writable by the app. The existing app generates separate operator and robot keys there. `backups` links to `/srv/tierrabot/backups`; `secrets` remains reserved. Root-only staging and archive paths are printed; keep the verified tar for recovery. Use the current runbook in the development checkout, as the snapshot contains older instructions.

Expect the loopback service to pass health and observer authentication twice, including after restart, with `Integrity OK` from the first backup. Docker's `unless-stopped` policy handles boot. **On failure**, inspect the last completed step, `sudo docker compose ps -a` and private logs from `/opt/tierrabot` if installed. Never clear directories or rerun initialization over partial state. After fixing an interrupted start with verified configuration and built image, use `sudo docker compose up -d --no-build --pull never --wait`. For the separate disposable update/rollback drill run `cd /opt/tierrabot` then `sudo make docker-check` during an idle maintenance window. It builds temporary test images; under sudo its disposable app uses the test runner's UID 0. Production runs with the dedicated UID. Keep the timer off.

## Login and acceptance

Server, after installation:

```bash
cd /opt/tierrabot
sudo make doctor
sudo docker compose ps
sudo docker compose exec -T server id
curl -fsS http://127.0.0.1:8000/health
```

Require `healthy`, nonzero UID/GID, `simulation`, expected revision, idle true and moving/armed/actuation/maintenance false. To transfer **only** the operator key privately, on the VM stage a short-lived copy as jfranco (outside Git), then on a trusted Wayland laptop with clipboard history disabled:

```bash
# VM, as jfranco
install -d -m700 "$HOME/.tierra-transfer"
(umask 077; set -C; sudo cat /srv/tierrabot/data/operator > "$HOME/.tierra-transfer/operator")
```

```bash
# Laptop; disable shell tracing and clipboard sync. Use pbcopy on macOS.
ssh -T jfranco@10.0.0.120 'cat ~/.tierra-transfer/operator' | tr -d '\r\n' | wl-copy
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8000:127.0.0.1:8000 jfranco@10.0.0.120
```

Open **http://127.0.0.1:8000/** exactly. Paste into Access key, store in a private password manager, clear clipboard (`wl-copy --clear`) and remove only the temporary copy (`ssh jfranco@10.0.0.120 'rm ~/.tierra-transfer/operator'`). Never put keys in URLs, logs or tickets. On exposure stop the service, securely archive the affected key outside the mount, restart and redistribute its generated replacement.

Test invalid login, then Take control → Arm → W → Space, add a marker, save a test map and Release. A second browser should observe, fail to take an occupied lease and be able to stop. Close clients. Verify idle, `sudo make backup`, `sudo docker compose restart server`, then health, fresh login and Load. Repeat after a separately authorized VM reboot. Ctrl-C closes the tunnel. `sudo docker compose down` stops production and retains data. See [recovery](04-backup-rollback.md) and [private iPhone access](03-network-access.md).
