# 3 · LAN only: trusted HTTPS and WSS

Server console, `/opt/tierrabot`, after [2](02-linux-server.md). Dedicated fresh server only. Reserve its private IPv4 via DHCP. Add a local DNS A record, e.g. `rover.home.arpa` → that reservation. Use home DNS on laptop, Pi and iPhone Wi-Fi. Verify `getent ahostsv4 rover.home.arpa` on Linux. No public DNS, forwarding, tunnels, UPnP mappings or external analytics. Disable guest access. Use a trusted subnet only.

1. Set variables in one shell. Use the actual LAN interface address, **never** a wildcard. The local port below must match `.env`; keep SSH access on the intended network before enabling UFW.

```sh
LAN_HOST=rover.home.arpa
LAN_PORT=443
HOST_PORT=8000
read -rp 'Reserved server private IPv4: ' LAN_BIND
read -rp 'Trusted IPv4 subnet in CIDR form: ' LAN
ip -br addr
sudo ufw default deny incoming
sudo ufw allow from "$LAN" to "$LAN_BIND" port 22 proto tcp
sudo ufw allow from "$LAN" to "$LAN_BIND" port "$LAN_PORT" proto tcp
sudo ufw enable
sudo ufw status verbose
```

Check IPv6 policy, existing rules and SSH session from console. Docker publishes only loopback; never rely on UFW to filter a Docker wildcard port.

2. Install host Caddy and use its private CA. **Only on a fresh dedicated Caddy installation**. Confirm Caddy supports the supplied file; if validation fails, keep the proxy stopped and inspect `sudo journalctl -u caddy -n 40`.

```sh
sudo apt install -y caddy
sudo systemctl stop caddy
sudo cp -n /etc/caddy/Caddyfile /etc/caddy/Caddyfile.before-tierra
sudo install -m644 deploy/Caddyfile /etc/caddy/Caddyfile
sudo install -d /etc/systemd/system/caddy.service.d
printf 'LAN_HOST=%s\nLAN_PORT=%s\nLAN_BIND=%s\nHOST_PORT=%s\n' "$LAN_HOST" "$LAN_PORT" "$LAN_BIND" "$HOST_PORT" | sudo tee /etc/caddy/tierra.env
printf '[Service]\nEnvironmentFile=/etc/caddy/tierra.env\n' | sudo tee /etc/systemd/system/caddy.service.d/tierra.conf
sudo caddy validate --envfile /etc/caddy/tierra.env --config /etc/caddy/Caddyfile
sudo systemctl daemon-reload
sudo systemctl enable --now caddy
ORIGIN="https://$LAN_HOST"
if [ "$LAN_PORT" != 443 ]; then ORIGIN="$ORIGIN:$LAN_PORT"; fi
sudo sed -i '/^ORIGIN=/d' .env
printf 'ORIGIN=%s\n' "$ORIGIN" | sudo tee -a .env
sudo docker compose up -d --no-build --pull never --wait
sudo ss -lntup
```

Expect Caddy on the selected address and HTTPS port only, Docker on 127.0.0.1, admin socket local. Validate before login. Origin must have no slash or path. Both browser and WebSocket derive from the page origin. `/robot` uses WSS and a separate key; no browser Origin allowed.

3. Copy **only the public root certificate** to a staging location for clients. Never transfer the CA private key.

```sh
sudo cp /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt /opt/tierrabot/lan.crt
sudo chmod 644 /opt/tierrabot/lan.crt
openssl x509 -in lan.crt -noout -fingerprint -sha256
curl --cacert lan.crt "$ORIGIN/health"
```

Laptop home, set `SERVER` to verified SSH destination. Replace example DNS and ports consistently.

```sh
scp "$SERVER:/opt/tierrabot/lan.crt" .
openssl x509 -in lan.crt -noout -fingerprint -sha256
curl --cacert lan.crt https://rover.home.arpa/health
curl --connect-timeout 3 http://rover.home.arpa:8000/health
```

First curl must pass after fingerprint comparison; second must fail. From guest Wi-Fi even HTTPS must fail. Stop on unexpected exposure. Verify clocks, DNS, subnet and certificate name on error. Never disable validation. Import the verified root into the laptop browser's certificate authorities. On iPhone transfer privately, install via Settings → General → VPN & Device Management, then General → About → Certificate Trust Settings → enable full trust. This grants trust to certificates signed by this CA; protect its key and remove trust when retiring it. Open `https://rover.home.arpa` on both. Test a bad key then operator login, observer stop and disarmed handoff. Use the same process for additional authorized computers.

4. With stationary disarmed simulation released, switch server in `/opt/tierrabot`:

```sh
sudo sed -i 's/^MODE=.*/MODE=bench/' .env
sudo docker compose up -d --no-build --pull never --wait
curl --cacert lan.crt "$ORIGIN/health"
```

Expect `bench` and unavailable measurements until [Pi setup](../robot.md). Switch back only deliberately with `MODE=simulation`, agent stopped and recreate. These commands assume a local source image. For managed hosts supply the current digest as in [4](04-backup-rollback.md).
