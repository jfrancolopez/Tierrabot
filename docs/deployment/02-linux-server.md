# 2 · Dedicated Linux server

Ubuntu 24.04 LTS example. Use a dedicated host, no public ingress, no shared automation or media server. Commands in the server's home directory first. No Pi required. Verify architecture and OS; use [matching vendor instructions](https://docs.docker.com/engine/install/) for other distributions. Hosted image is amd64; build locally on other supported architectures after testing.

```sh
uname -m
dpkg --print-architecture
sudo apt update
sudo apt install -y ca-certificates curl git make sqlite3 python3 util-linux openssl ufw
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu noble stable" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker compose version
```

Use only reviewed source. Until pushed, the upstream clone will **not** contain local commits. Transfer a reviewed Git bundle privately or wait for publication. Never deploy a PR checkout. On a new server after publication:

```sh
sudo git clone https://github.com/jfrancolopez/Tierrabot.git /opt/tierrabot
cd /opt/tierrabot
sudo git log -1 --oneline
sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin tierra-server
sudo install -d -m700 -o tierra-server -g tierra-server data
sudo install -m600 .env.example .env
printf 'TIERRA_UID=%s\nTIERRA_GID=%s\n' "$(id -u tierra-server)" "$(id -g tierra-server)" | sudo tee -a .env
sudo make doctor
sudo make docker-up
sudo make status
curl -fsS http://127.0.0.1:8000/health
sudo cat data/operator
```

First install only. Existing account, `.env` or data? Stop and verify ownership and configuration; never overwrite them. Keep repository, `.env`, deploy scripts and backups root-owned and protected. Only `data/` belongs to the container UID. Defaults: `MODE=simulation`, `HOST_PORT=8000`, `DATA_DIR=./data`, `TIERRA_IMAGE=tierrabot:local`. Source builds set `VERSION` from Git. `ORIGIN` defaults to HTTP loopback. Single worker, read-only root FS, dropped capabilities, restart unless stopped. App creates **two** private random 0600 keys and `data/simulation.db` on first simulation start. No generic default password. Wrong key must fail. A service restart invalidates sessions. To rotate a key, stop, move only that key into a secure private archive, restart and distribute its replacement separately.

Expect healthy, `armed:false`, `moving:false`, `actuation:false`. On failure run `sudo make logs`, check data UID, key modes and port. For initial laptop test, from laptop home set `SERVER` to your SSH destination then `ssh -N -L 8000:127.0.0.1:8000 "$SERVER"` and use the loopback test in [1](01-local-development.md). Close tunnel before configuring [LAN](03-network-access.md).

For a planned restart, release control or stop the Pi service first, then `sudo docker compose restart server`. Verify health, key access and map reload; after a supervised host reboot repeat those checks. `sudo make docker-down` stops the project without removing data. Offline operation uses cached images; use `sudo docker compose up -d --no-build --pull never --wait` for a previously built local tag. For managed GHCR images follow [4](04-backup-rollback.md).
