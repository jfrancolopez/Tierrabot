# 3 · Private iPhone and laptop access

Future change only, after [loopback acceptance](02-linux-server.md). Keep SSH and console recovery available. No public DNS record, WAN rule, port forwarding, UPnP mapping, cloud proxy or tunnel service. Do not enable UFW remotely.

## UniFi operator

1. Network → Client Devices → VM `tierrabot` → Settings: confirm fixed address `10.0.0.120` for the `ens18` MAC. Do not change the Proxmox host. In Network → Settings → Policy Engine → DNS Records (older versions: Routing → DNS), add a **local A** record `tierrabot.ladomum.com` → `10.0.0.120`. If DHCP distributes a different resolver, add it there. No AAAA record. Renew Wi-Fi leases; verify the private answer on both trusted networks (`getent ahostsv4 tierrabot.ladomum.com`). Check VPN, encrypted DNS and filtering if answers differ.
2. Identify the phone's trusted SSID/VLAN and reserved address. In zone firewall policies allow established replies, preserve management SSH from `10.0.40.0/24`, allow TCP 443 to the VM from the approved phone and laptop, and deny other clients/guests/IoT before any broader allow. Deny routed 8000/18000. Review IPv6 too. Same-VLAN traffic can bypass the gateway: require equivalent host or switch controls and verified SSH recovery before proceeding. Review `sudo nft list ruleset`, test a second SSH session and verify no WAN mapping. Keep loopback-only if isolation is uncertain.

## Future administrator step · clean Debian Caddy host only

After network approval, stop, disarm, release, close the tunnel and confirm idle. The following block assumes Caddy absent, no other web service and ports 80/443/2019 free. Mask before package installation to prevent the stock wildcard listener. Stop on any error. Preserve existing sites if present. Use Bash:

```bash
(
  set -euo pipefail
  cd /opt/tierrabot
  sudo test ! -e /etc/caddy
  sudo systemctl mask caddy.service
  sudo apt-get install --no-install-recommends caddy
  sudo cp -n /etc/caddy/Caddyfile /etc/caddy/Caddyfile.before-tierra
  sudo install -m644 deploy/Caddyfile /etc/caddy/Caddyfile
  sudo install -d /etc/systemd/system/caddy.service.d
  printf '%s\n' '[Service]' 'Environment=LAN_HOST=tierrabot.ladomum.com LAN_BIND=10.0.0.120 LAN_PORT=443 HOST_PORT=8000' |
    sudo tee /etc/systemd/system/caddy.service.d/tierra.conf >/dev/null
  sudo -u caddy env HOME=/var/lib/caddy LAN_HOST=tierrabot.ladomum.com LAN_BIND=10.0.0.120 LAN_PORT=443 HOST_PORT=8000 \
    caddy validate --config /etc/caddy/Caddyfile
  sudo sed -i 's|^ORIGIN=http://127.0.0.1:8000$|ORIGIN=https://tierrabot.ladomum.com|' /srv/tierrabot/config/server.env
  sudo grep -qxF 'ORIGIN=https://tierrabot.ladomum.com' /srv/tierrabot/config/server.env
  sudo docker compose up -d --no-build --pull never --wait
  sudo systemctl unmask caddy.service
  sudo systemctl daemon-reload
  sudo systemctl enable --now caddy.service
  sudo ss -lntup
)
```

Require only the reserved address on TCP 443, local Caddy admin and loopback Docker 8000, no HTTP redirect port. `tls internal` uses the local CA; automatic WebSocket upgrade carries `/ws`. The app accepts one exact browser Origin; the HTTP tunnel login stops working after this switch. Simulation rejects `/robot`. For later separately approved diagnostics see [Pi](../robot.md); never switch modes during this trial.

```bash
# VM: export only the public certificate
sudo install -m644 /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt /opt/tierrabot/lan.crt
openssl x509 -in /opt/tierrabot/lan.crt -noout -fingerprint -sha256
# Laptop: use verified SSH host key, compare fingerprints before trusting
scp jfranco@10.0.0.120:/opt/tierrabot/lan.crt .
openssl x509 -in lan.crt -noout -fingerprint -sha256
curl --cacert lan.crt https://tierrabot.ladomum.com/health
curl --connect-timeout 3 http://10.0.0.120:8000/health
```

First curl must pass, second must fail. Test guest denial with `curl --connect-timeout 3 --cacert lan.crt --resolve tierrabot.ladomum.com:443:10.0.0.120 https://tierrabot.ladomum.com/health` from that network; require network denial, not a certificate error. Check cellular separately. On exposure or validation failure stop Caddy and investigate. Never bypass trust. Protect the CA private key; this root can authorize other sites too.

## iPhone 12

1. Import verified root in the laptop browser. Privately transfer **only** `lan.crt` by AirDrop or trusted local file transfer. On iPhone open it → allow profile → Settings → General → VPN & Device Management → downloaded profile → verify details → Install with passcode. Settings → General → About → Certificate Trust Settings → enable full trust for that root. Remove profile when retired.
2. Join trusted Wi-Fi. In Safari open `https://tierrabot.ladomum.com/health`, then `/drive`. Require no warning, correct version, simulation and no actuation. Test bad key, then autofill the operator key from the private password manager. Connected and acknowledged STOP during an isolated simulation prove authenticated WSS. Share → Add to Home Screen → Open as Web App if offered → Add. Relaunch and log in again. The manifest requests standalone `/drive`; no offline control, cached commands or saved armed state.
3. With laptop observing, test portrait and landscape, reachability of Stop, Step, Hold/release, drag off, multitouch interruption, Bucket full, marker, observer stop and disarmed handoff. During a simulated hold try app switch, screen lock and Wi-Fi loss separately. Watch the laptop for motion expiry; record observed times, iOS version, orientation and failures privately. Require no spontaneous movement on return. After disconnect require new authentication, claim and arm. Stop testing on unexpected motion.

To revert after release: `sudo systemctl disable --now caddy`, restore the exact `ORIGIN=http://127.0.0.1:8000` line with `sudoedit /srv/tierrabot/config/server.env`, then from `/opt/tierrabot` run `sudo docker compose up -d --no-build --pull never --wait`. Repeat tunnel acceptance. Retain CA storage privately.
