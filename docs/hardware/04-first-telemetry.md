# First two-sensor session · Pi 4 → Uno R3

**Read-only. Disconnect the V20 pack and adapter, both BTS7960s, motors, conveyor and all external Uno power. No Pi GPIO wiring.** Use a known-good USB data cable. This is a procedure for a future authorized session. The port 18000 preview is simulation only and rejects robot connections.

## Prepare the Pi

1. On the laptop generate a dedicated SSH key (`ssh-keygen -t ed25519 -f ~/.ssh/tierra_pi`, unused name). Use Raspberry Pi Imager → Pi 4 → Raspberry Pi OS Lite (64-bit). Select the correct microSD; writing erases that card. Customize hostname, user, region and trusted Wi-Fi credentials. Enable SSH with public-key authentication and supply `~/.ssh/tierra_pi.pub`. Eject the card.
2. Insert card, boot Pi with its own rated USB-C supply. Find its lease in UniFi. Verify the SSH host fingerprint at the console before accepting. From the laptop `ssh -i ~/.ssh/tierra_pi USER@PI_ADDRESS`. Confirm `uname -m` gives `aarch64`, `timedatectl` shows synchronized time and `getent ahostsv4 tierrabot.ladomum.com` gives the private VM address. Never enter credentials in Git.
3. On the Pi run [robot steps 1–2](../robot.md) for `python3-venv`, USB utilities, certificates, the `tierra` account and `dialout`. With no Uno attached run `lsusb` and `ls -l /dev/serial/by-id/ /dev/serial/by-path/`. Plug only the **bare** Uno into Pi USB-A, repeat, record the single new stable link, unplug. If ambiguous, stop. No `/dev/ttyACM0` guess.

## Prepare the board · laptop

4. Verify the board is a **5 V ATmega328P Uno R3**. Review [manifest](../../protocol/uno.json), [firmware](../../robot/firmware/src/main.cpp) and [pin worksheet](01-bench.md). With no board connected run:

```sh
uv tool install platformio==6.2.0 --python 3.12
make firmware
pio device list
```

5. Compilation alone never uploads. **Only with separate explicit authorization to flash**, attach bare Uno to laptop USB, close serial monitors, run `pio device list` again and identify the single added port. Manual upload, laptop only:

```sh
read -rp 'Verified bare R3 port: ' PORT
pio run -d robot/firmware -e diagnostic -t upload --upload-port "$PORT"
```

Require successful verification. Unplug USB. Never flash a board with peripherals or power circuitry attached.

## Private server prerequisite

6. A separately approved M2.3 installation with [trusted HTTPS](../deployment/03-network-access.md) is required. The M2.2 installer pins older source. Do not use it to upgrade the preview. Before changing modes, close clients, stop the agent, confirm idle, disarmed, no actuation and back up. On an approved M2.3 deployment with the same Debian layout, set only `MODE=bench` via `sudoedit /srv/tierrabot/config/server.env`; keep `ORIGIN=https://tierrabot.ladomum.com`. From `/opt/tierrabot` run `sudo docker compose up -d --no-build --pull never --wait` and `curl --cacert lan.crt https://tierrabot.ladomum.com/health`. Require **bench** and `actuation:false`. No automatic mode change.
7. Follow [robot steps 4–5](../robot.md) exactly: use authenticated SSH to transfer the reviewed agent, locked requirements, unit, public CA and separate **robot** key. Match the CA SHA-256 fingerprint. Install the public CA on Pi, create `/opt/tierra/venv`, install requirements there, use `/etc/tierra/key` (0600) and `/etc/tierra/agent.env` with `URL=wss://tierrabot.ladomum.com/robot` and the stable `DEVICE` path. Never use the operator key here. Keep certificate verification enabled. Start `tierra-agent` with the bare board connected. Opening USB can reset the Uno; allow settling.
8. On the laptop open `/diagnostics` over trusted HTTPS, authenticate as operator. Require PHYSICAL HARDWARE, read-only, Pi online, USB Online, compatible R1/T1 and `uno-r3-d1`. With switches absent expect both inputs open; disconnected echo inputs can float. Ignore their values. For practice without hardware use `make bench` on an isolated development workstation: the Synthetic PTY label must appear.

## Power off before every wiring change

9. Stop the agent (`sudo systemctl stop tierra-agent`), unplug USB from Uno and verify no other supply. Confirm module part numbers, pin labels, logic levels, current budget and rail continuity. **Only verified 5 V HC-SR04-compatible TRIG/ECHO modules** may use this table. Unknown, industrial, analog, three-wire, I²C or other sensors require separate review. Verify connector orientation by printed names.

|Signal|Front left → Uno|Front right → Uno|
|---|---|---|
|VCC|5V logic rail|5V logic rail|
|GND|GND|GND|
|TRIG|D5|D8|
|ECHO|D6|D12|
|Switch COM|GND|GND|
|Switch NC|A0|A1|
|Switch NO|insulated|insulated|

Use a meter: COM–NC conducts at rest, opens when pressed. A broken wire also reports open. These are diagnostic inputs only. Leave D0/D1 for serial, D9/D10/D4 and D3/D11/D7 unconnected, all spares free. No 5 V signal goes to Pi GPIO.

10. Fit switches and left module only. Check 5V/GND for shorts and inspect pin by pin. With Pi powered, connect Uno USB as its sole supply, then `sudo systemctl start tierra-agent`. Test left. Stop service and unplug USB before adding right. Repeat inspection, power and test. Use a flat target at measured 30 cm then 60 cm per side. Check sensor order, age, errors and each switch independently. Capture readings privately. Timeout means unknown clearance. Save no private observations to Git.

## Prove loss and recovery

11. Disconnect USB without disturbing leads. Keep the Pi running. Expect Pi online, Arduino unavailable, no stale live distances. Reconnect the same USB port; verify settling, compatible firmware, fresh pairs and recovery count. Do not accept stale readings.
12. With local console recovery available, disconnect **Pi Wi-Fi only** using the Pi console network menu. Do not cut the VM's management network. Expect Pi offline and both samples unavailable. Rejoin trusted Wi-Fi and require reconnect count to increase, fresh readings and no motion controls. Stop service, unplug Uno, shut down Pi before storage. Restore server simulation only after deliberate agent shutdown and approved mode change.
13. Missing USB: check data cable, `lsusb`, stable path, `id tierra`, competing monitors. Stale/invalid: check board build, 115200 baud, wiring, target angle and sensor identity. Connection retry: `sudo journalctl -u tierra-agent -n 30 --no-pager` locally; verify clock, DNS, CA, mode and key ownership. Stop on heat, repeated reset, unexpected output or conflicting identities. No motor test follows this procedure.
