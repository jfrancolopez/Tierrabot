# 1 · Laptop development

All commands run in a Linux terminal at checkout root. Leave robot equipment disconnected. For server installation skip to [2](02-linux-server.md). No `.venv`, temporary library path or global Node installation is needed for Docker.

## Docker route

Docker Engine 28+ with local Linux socket, BuildKit/buildx, Compose 2.20.2+, GNU Make, Git, Python 3.11+ with SQLite, Bash, curl, sqlite3 and flock. First build downloads packages; running the built image needs no Internet. Use one mode per port. Never run test targets against an untrusted checkout on your LAN.

```sh
make doctor
id
getent group docker
docker context ls
ls -l /var/run/docker.sock
systemctl is-active docker.socket docker.service
docker version
docker compose version
```

Pass: client **and server** versions. `doctor` inspects executables, effective Compose settings and existing file permissions without starting services. Optional native prerequisites may show CHECK on a Docker-only host. On a fresh checkout expect UID/config checks until initialization.

If the socket is `root:docker` mode 660 and your account appears in `getent` but not `id`, log out fully and back in, or enter a refreshed shell with `newgrp docker`. Exit that subshell with `exit`. A socket-activated daemon can be inactive before first connection. If both units are inactive, an administrator can start the system service with `sudo systemctl start docker.service`. Membership already granted needs no second `usermod`. Docker group access is effectively root access. Never loosen the socket. For intentional rootless installations check `systemctl --user status docker`, `docker context show` and `$XDG_RUNTIME_DIR/docker.sock`; do not mix daemon stores or assume host UID mapping. This guide was tested with the system daemon.

```sh
make docker-up
make status
curl -fsS http://127.0.0.1:8000/health
cat data/operator
```

`docker-up` initializes missing `.env` and `data/`, selecting the current UID and primary GID. Existing config and keys stay untouched. If reusing old data, match `TIERRA_UID`/`TIERRA_GID` to its owner before starting. Restrict an existing dedicated user-owned directory with `chmod 700 data` and its keys with `chmod 600 data/operator data/robot`. Never change Docker socket permissions. If 8000 is occupied, set `HOST_PORT` in `.env` before starting; the default loopback Origin follows it. Do not configure LAN `ORIGIN` for this check.

Open `http://127.0.0.1:8000` with the configured port. Expect simulation; bad key disconnects. Paste the private key, Take control → Arm → W once → Space. Confirm disarmed, add Marker, save and reload. Second browser observes and can stop; release disarmed to transfer. Inspect `make logs` on failure. `make docker-down` removes this stack, retaining the bind mount.

## Tests and native option

```sh
make docker-test
make docker-check
```

The test stage uses a digest-pinned Ubuntu Playwright Python image matched to `tests/requirements.txt` (1.66.1), g++, OpenSSL and bundled browser dependencies. Both WebKit and Chromium must launch. Test runtime uses `--network none`; loopback and PTYs still work. `docker-check` builds two versions of the same source in a private temporary Compose project, exercises local health, control, persistence, digest update/restore and Caddy, and cleans its own containers. No registry push. It requires a local Docker engine with local image digests (containerd image store), access to bind mounts and enough space for the test images.

Native option: install uv, Node 22.12+ or 24 with npm, g++ and OpenSSL. `make setup` builds a Python 3.12 venv from locked requirements, runs npm ci and installs both browsers. On a supported Ubuntu development host use `.venv/bin/playwright install --with-deps chromium webkit` to add OS libraries if needed. `make test` runs native tests; a missing WebKit library can cause a reported skip. Use Docker for full validation on Arch/Omarchy. No private library copies required.

```sh
make sim
```

Ctrl-C, then `make bench` for simulated serial diagnostics. Set `HOST_PORT=8100 make sim` for an alternate native port. Native commands consume shell variables, not Compose `.env`. The PTY sends synthetic 30/60 cm samples. Neither command connects to motors. Keep native data separate from a running Compose instance.
