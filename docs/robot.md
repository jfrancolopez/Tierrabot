# Track 2 · USB diagnostics only

Start with the [two-sensor walkthrough](hardware/04-first-telemetry.md) for the bench mode prerequisite, wiring and disconnect tests. The temporary simulator cannot accept a Pi connection.

Keep drivers, pack and motors disconnected throughout. No Pi GPIO or serial dongle. Never probe arbitrary serial ports. Unplug USB before moving leads.

1. **Ready — laptop, home.** `ssh-keygen -t ed25519 -f ~/.ssh/tierra_pi` (use an unused name). In Raspberry Pi Imager choose Pi 4, OS Lite 64-bit, verify target microSD before erasing. Customize unique hostname, user, locale, private Wi-Fi/country, SSH public-key only using `~/.ssh/tierra_pi.pub`. Boot Pi alone on verified USB-C supply. Find DHCP lease in router or mDNS. Set `PI` to your user@hostname.local on laptop and server, each with its own authorized SSH key; verify host key at console before accepting.

```sh
read -rp 'Pi login destination: ' PI
ssh -i ~/.ssh/tierra_pi "$PI" 'uname -m'
```

Expect `aarch64`. If absent, check power, DHCP, radio band, user and key before continuing. Authorize the server's public key separately if using server-to-Pi copy.

2. **Requires software — Pi SSH home.** Install native tools, create unprivileged service identity. Use [bench §2](hardware/01-bench.md) before and after inserting bare Uno. Record only the newly appearing symlink. For duplicate or missing IDs use a labeled USB socket's by-path instead. Stop if uncertain.

```sh
sudo apt update
sudo apt install -y python3-venv usbutils ca-certificates curl openssl
sudo useradd --system --user-group --groups dialout --no-create-home --shell /usr/sbin/nologin tierra
id tierra
lsusb
ls -l /dev/serial/by-id/ /dev/serial/by-path/
```

Expect dialout. If account already exists verify it belongs to this installation; `sudo usermod -aG dialout tierra` then restart service. Unplug bare board.

3. **Blocked by R3 identification — Linux laptop, checkout root.** Confirm ATmega328P 5 V Uno R3 and no peripherals or second supply. Install uv and compile before USB insertion:

```sh
uv tool install platformio==6.2.0 --python 3.12
make firmware
pio device list
```

Expect environment `diagnostic`, platform atmelavr 5.1.0, board `uno`, framework Arduino. Review source and manifest. Only if owner explicitly authorizes manual flash: attach **bare** Uno to laptop, close monitors and confirm one new port. Agent must be stopped and physically disconnected.

```sh
pio device list
read -rp 'Verified laptop Uno port: ' PORT
pio run -d robot/firmware -e diagnostic -t upload --upload-port "$PORT"
```

Require successful verification. On failure unplug, check board, cable, port ownership (`ls -l "$PORT"` before unplugging), group membership and bootloader; never guess another port. Disconnect USB. Move **bare** Uno to the recorded Pi socket. Repeat discovery if changed. Leave the sensor harness off until the bare-board agent check passes.

4. **Requires trusted LAN — dedicated server, checkout root.** Finish [server](server.md) and set bench mode. Copy trusted code and public CA; send only robot key over authenticated SSH, never as a command argument. Set `PI` as above.

```sh
read -rp 'Pi login destination: ' PI
scp robot/agent/agent.py robot/agent/requirements.txt deploy/tierra-agent.service lan.crt "$PI:"
sudo cat /srv/tierrabot/data/robot | ssh "$PI" 'umask 077; cat > tierra.key'
```

Expect files in Pi home. On SSH failure remove any partial key and repeat after fixing authentication.

5. **Pi SSH home.** Compare `openssl x509 -in lan.crt -noout -fingerprint -sha256` to server fingerprint before trust. Substitute actual DNS name. Use exact verified stable link, not tty numbering.

```sh
sudo install -m644 lan.crt /usr/local/share/ca-certificates/tierra.crt
sudo update-ca-certificates
SERVER_NAME=tierrabot.ladomum.com
curl -fsS "https://$SERVER_NAME/health"
read -rp 'Full verified /dev/serial/by-id/ or by-path link: ' DEVICE
sudo -u tierra test -r "$DEVICE" && sudo -u tierra test -w "$DEVICE"
sudo install -d /opt/tierra /etc/tierra
sudo install -m644 agent.py /opt/tierra/
sudo python3 -m venv /opt/tierra/venv
sudo /opt/tierra/venv/bin/pip install -r requirements.txt
sudo install -o tierra -g tierra -m600 tierra.key /etc/tierra/key
rm tierra.key
printf 'URL=wss://%s/robot\nDEVICE=%s\n' "$SERVER_NAME" "$DEVICE" | sudo tee /etc/tierra/agent.env
sudo install -m644 tierra-agent.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now tierra-agent
sudo journalctl -u tierra-agent -n 30 --no-pager
```

Expect bench v1 health and service without retry loop after auto-reset. If not, stop service and check DNS, clock, CA chain, dialout, exact device, separate key, MODE and that no other process owns USB. No Docker. Updates are manual: stop service, verify matching reviewed artifact SHA and protocol, repeat install, start, rerun gates.

6. **Requires hardware — Pi home and authenticated browser.** Include `:port` in `SERVER_NAME` for non-default HTTPS. Confirm BENCH DIAGNOSTICS, PHYSICAL HARDWARE, uno-r3-d1 and current age. Both bare switch inputs should be open. Disconnected echo channels are untrusted. Continue [assembly sheet steps 9–18](hardware/00-assembly.md). On USB removal expect agent online, Arduino unavailable; on agent stop expect both links lost. Recovery must remain disarmed. Record captures privately before reloading; notes are volatile.

7. **Removal — Pi home**, stop then unplug. Only remove dedicated installation files.

```sh
sudo systemctl disable --now tierra-agent
sudo rm /etc/systemd/system/tierra-agent.service /etc/tierra/key /etc/tierra/agent.env /usr/local/share/ca-certificates/tierra.crt
sudo systemctl daemon-reload
sudo update-ca-certificates --fresh
sudo rm -r /opt/tierra/venv /opt/tierra/agent.py
sudo userdel tierra
```

Confirm `systemctl status tierra-agent` reports missing and dashboard unavailable. Rotate robot key on server before reuse.
