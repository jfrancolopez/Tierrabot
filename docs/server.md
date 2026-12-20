# Track 1 · dedicated Linux server

Commands run in the checkout root on the server unless marked. Use a dedicated host, no WAN NAT, tunnels or automatic port mappings. Keep keys, backups, notes, addresses and real maps private.

1. **Ready — Ubuntu 24.04 LTS example** (home directory). Check architecture and install Docker from its signed repository.

```sh
uname -m
dpkg --print-architecture
sudo apt update
sudo apt install -y ca-certificates curl git sqlite3 caddy ufw
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo docker compose version
git clone https://github.com/jfrancolopez/Tierrabot.git
cd Tierrabot
```

Expect amd64 or arm64 and Compose v2+. Use the matching [Docker instructions](https://docs.docker.com/engine/install/) on other distributions. Use the reviewed local checkout until published. For local simulation without Docker see README.

2. **Requires software — first start**. Only copy the example on first install. Keys are generated independently on first startup (0600). Use a private terminal.

```sh
umask 077
cp -n .env.example .env
mkdir -p data
sudo docker compose up --build -d
sudo docker compose ps
curl -fsS http://127.0.0.1:8000/health
sudo cat data/operator
```

Expect simulation/v1. Retry curl after startup. On server desktop open http://127.0.0.1:8000 (or laptop home: `ssh -N -L 8000:127.0.0.1:8000 "$SERVER"` after setting SERVER to your SSH destination). Paste key. A wrong key must disconnect. Test Take control, Arm, W, Space, Marker, Map tools → Save, reload and load. Other browsers may stop but cannot drive until disarm and release. Stop on discrepancies. `sudo docker compose logs --tail 80` for build/port errors; `sudo docker compose restart` disconnects drivers. Do not alternate root-owned Docker data and native runs under a different user. To rotate, stop, securely relocate the affected key file outside the tree, start and distribute replacement.

3. **Requires local trust — LAN example**. On an isolated trusted Wi-Fi, reserve a server address and create a local DNS A record `rover.home.arpa` pointing to it. Replace example name everywhere. Verify `getent hosts rover.home.arpa` on server and laptop, and use the same DNS on phone/Pi. No external DNS required. On a dedicated fresh Caddy installation only:

```sh
read -rp 'Reserved private IPv4: ' ADDR
read -rp 'Trusted LAN CIDR: ' LAN
sudo ufw allow from "$LAN" to any port 22 proto tcp
sudo ufw allow from "$LAN" to "$ADDR" port 443 proto tcp
sudo ufw default deny incoming
sudo ufw enable
sudo ufw status verbose
sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.before-tierra
printf '{\n auto_https disable_redirects\n}\nrover.home.arpa {\n bind %s\n tls internal\n reverse_proxy 127.0.0.1:8000\n}\n' "$ADDR" | sudo tee /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl restart caddy
sed -i 's|^ORIGIN=.*|ORIGIN=https://rover.home.arpa|' .env
sudo docker compose up -d
sudo ss -lntp
sudo cat /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt > data/lan.crt
openssl x509 -in data/lan.crt -noout -fingerprint -sha256
curl --cacert data/lan.crt https://rover.home.arpa/health
```

Confirm SSH subnet before enabling firewall from console. Expect TCP 443 only on the selected address, 8000 only loopback. From laptop home after secure copy of **only** lan.crt and fingerprint comparison: `curl --cacert lan.crt https://rover.home.arpa/health` must pass; `curl --connect-timeout 2 http://rover.home.arpa:8000/health` must fail. Check guest network cannot connect. Fix binding, routing and firewall before login. Install this CA in laptop browser trust store; transfer the verified certificate privately to iPhone, install in Settings → General → VPN & Device Management, enable full trust under About → Certificate Trust Settings. Open https://rover.home.arpa on both. Sockets use that origin and WSS. Never bypass warnings; check DNS, clocks, fingerprint and exact ORIGIN (no trailing slash). Protect the CA signing key. No physical LAN verification claimed.

4. **Requires software — bench**. Stationary, disarmed, release first. `sed -i 's/^MODE=.*/MODE=bench/' .env` then `sudo docker compose up -d`. Expect BENCH unavailable until [agent](robot.md) connects. Reverse with `MODE=simulation` in `.env` and recreate. No automatic fallback.

5. **Maintenance — offline manual procedure**. Announce downtime, stop, release, prevent access and stop service before taking an update. From root:

```sh
sudo docker compose stop
mkdir -p -m700 "$HOME/tierra-backup"
git rev-parse HEAD > "$HOME/tierra-backup/revision"
sudo sqlite3 data/simulation.db ".backup '$HOME/tierra-backup/simulation.db'"
sudo sqlite3 "$HOME/tierra-backup/simulation.db" 'pragma integrity_check;'
git pull --ff-only
sudo docker compose up --build -d
curl -fsS http://127.0.0.1:8000/health
```

Expect `ok` and correct mode. Use a fresh backup directory per update; retain local secrets separately. If pull, build or health fails, inspect logs. On a clean tree rollback to the recorded revision and compatible snapshot:

```sh
sudo docker compose down
git switch --detach "$(cat "$HOME/tierra-backup/revision")"
sudo mv data/simulation.db data/failed.db
sudo cp "$HOME/tierra-backup/simulation.db" data/simulation.db
sudo docker compose up --build -d
sudo docker compose ps
```

Check health, login and saved map before re-opening access. Never resume a mission on startup.

6. **Optional release timer — blocked until published, reviewed and Docker-tested.** Hosted main build targets amd64; use source builds elsewhere. Requires a dedicated root-owned reviewed checkout at `/opt/tierrabot` (including deploy scripts and `.env`, not writable by others), sqlite3, curl, python3, flock and Docker. Never run a PR checkout on the host. Use a read-only packages credential via `sudo docker login ghcr.io` if private. Bootstrap while offline for control, after backup, substituting the digest from the trusted job summary:

```sh
read -rp 'Reviewed ghcr.io/...@sha256:...: ' IMAGE
sudo docker pull "$IMAGE"
sudo env TIERRA_IMAGE="$IMAGE" docker compose up -d --no-build --wait
sudo install -m644 deploy/tierra-update.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tierra-update.timer
sudo systemctl list-timers tierra-update.timer
```

Expect an hourly check. The host locks concurrent jobs, requires a GHCR rollback digest, sets a shared maintenance file blocking claims, arms and new agent sessions, then defers unless idle health is confirmed. Disconnect the agent and release control to allow updates. No incoming webhook. The script backs up the simulation DB, recreates from a digest, checks health and mode, restores on failure. A remaining `data/maintenance` after failure means investigate and verify compatible data and service before clearing manually. Inspect `sudo journalctl -u tierra-update`. For manual rollback stop timer (`sudo systemctl disable --now tierra-update.timer`), preserve current data, release clients and run `sudo bash deploy/update.sh rollback` from root with known good idle health. This replaces data with the previous snapshot. For unknown health use offline procedure above. Avoid bare `compose up` on managed hosts; use the reviewed digest. Firmware and Pi artifacts are explicit manual updates only.
