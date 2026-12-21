# TierraBot • USB bench build sheet

Print this page and [the connection drawing](bench.svg). Also print the [software commands](../robot.md). Tick only after observing each result. Keep filled sheets and photos private. **This sheet is for sensors and switches only.**

![Uno R3 sensor and bumper connections, by signal name](bench.svg)

**OFF** below means Pi shut down (`sudo poweroff`, wait for shutdown), USB-C out, Uno USB unplugged, all sources removed. **USB** means the Pi has its own verified supply and the Uno gets power from exactly one USB data cable. During upload only, the laptop replaces the Pi. Never change a jumper, connector or switch lead while powered. No connections to Pi GPIO, Uno VIN, barrel jack or any driver. Leave all four BTS7960s, RS550 pair, wiper motor, V20 and adapter, unknown 5–13 V supply and power modules completely disconnected. Insulate loose leads separately.

## A · Prepare before software is ready

1. [ ] **OFF · identify.** On a dry nonconductive bench lay out Pi 4 Model B, microSD, 5 V/3 A Pi USB-C supply, USB-A data cable fitting the Uno, **5 V Uno R3 ATmega328P**, two 5 V HC-SR04 boards and two roller switches with COM/NC contacts. Read the actual printing on each side. Stop for R4, 3.3 V, different names or unknown ratings. A meter cannot identify a board revision or certify supply capacity. Photos: Uno ___ left ___ right ___ switch markings ___.
2. [ ] **OFF · tools.** Get a multimeter, flat target, ruler, insulation, labels, strain relief, removable insulated jumpers (female for exposed sensor pins, male for Uno sockets), and two separate low-current distribution strips. Optional matched crimp tool/receptacles or iron and heat shrink for switch lugs. No LEDs, resistors, custom PCB or fabrication needed. Keep metal chips, plasma cutting and welding away. Printed holders must leave transducers and rollers clear.
3. [ ] **OFF · meter setup.** Black lead in COM, red in V/Ω, never A. On continuity, probes together should beep, apart should read open/OL. First check **loose wire harness only**, end to end, then between adjacent wires. Label both ends FL/FR as viewed from behind looking forward. Do not infer anything from wire color. If a wire fails, replace it. Never use resistance or continuity on a live circuit.
4. [ ] **OFF · distribution.** Mark one isolated breadboard strip `+5`, one `0V`. Check continuity along every intended hole of each empty strip; check isolation across strips. Split rails often stop halfway. Use only a verified continuous section. Prepare one feed per strip, two sensor branches each, plus two COM returns on `0V`. No solder. Leave feeds detached from Uno. Fail if strips are shorted. Record ___.
5. [ ] **OFF · loose switches.** Measure COM ↔ NC separately: left rest ___ pressed ___; right rest ___ pressed ___. Require continuity at rest, OL held pressed and continuity on release. The opposite pair is normally open. Insulate NO individually. Prepare two leads per switch using [lug or crimp instructions §3](01-bench.md#3-wire-the-bumpers-with-usb-unplugged--ready-after-comnc-measurement-attach-after-flash). Retest at the free ends while flexing gently. Replace intermittent parts. Leave unattached.

## B · Software and bare board

6. [ ] **OFF → Pi only.** Follow [robot steps 1–2](../robot.md) for imaging, Wi-Fi, SSH key and dialout. Insert the card with Pi unplugged; then plug only the verified USB-C supply into Pi power. No solder or meter probes in USB sockets. Require SSH and `aarch64`. Resolve boot, key or router issues before proceeding.
7. [ ] **Bare USB only.** Compare Pi `lsusb` and serial links before/after the bare Uno. Label the new by-id link or fixed by-path socket. No new device? Swap to a known data cable. Disconnect Uno from Pi. On laptop compile `make firmware`, compare [pin manifest](../../protocol/uno.json) to markings. Only after owner approval use [robot step 3](../robot.md) to upload to **bare Uno** over laptop USB. Require successful verification, unplug. Never leave an uploader, monitor and agent competing for a port. No meter or solder on USB.
8. [ ] **Requires server.** Verify [LAN access](../deployment/03-network-access.md), set `MODE=bench`, recreate, and confirm **BENCH DIAGNOSTICS** with no drive controls. Follow [robot steps 4–5](../robot.md) to install the Pi agent with the bare flashed Uno on its recorded USB socket. Require agent and firmware `uno-r3-d1` online. Unconnected NC pins should both report open. Ignore floating echo inputs. If unavailable check logs, CA trust, separate key, mode, port access and firmware. Stop agent with `sudo systemctl stop tierra-agent`, then go OFF.

## C · Connect one circuit at a time

Before each USB test, **OFF**: check the loose harness against the table, verify no sustained short from +5 to 0V, look for shifted connectors, stray strands and exposed conductors. Stop on uncertainty. Use connector labels, never connector order. Female jumpers on sensors need no solder. Use a single removable feed for each Uno rail.

|Step / state|Exact connections and direction|Check before continuing|
|---|---|---|
|9 [ ] OFF, feed|Uno `5V` → `+5`; Uno `GND` ↔ `0V`. No VIN or 3V3.|Continuity of detached feed leads to intended strip only. Wrong or split rail? Re-seat and recheck.|
|10 [ ] OFF, left bumper|Left COM → `0V`; NC → Uno `A0` (digital input pulled up internally to 5 V). NO unused.|Unplug Uno end for resistance check: A0 lead to return conducts at rest, opens pressed. Reconnect. Always open? Check NC and crimp.|
|11 [ ] OFF, right bumper|Right COM → `0V`; NC → Uno `A1` (same input). NO unused.|Repeat only for A1. Check each switch changes only its own loop. Permanently closed can mask a fault: inspect shorts.|
|12 [ ] OFF, left ultrasonic|Left `VCC` ← `+5`, `GND` ↔ `0V`, `TRIG` ← Uno **D5** (5 V output), `ECHO` → Uno **D6** (5 V input).|Trace four leads individually with harness detached. Verify printed VCC and GND twice. D5/D6 are digital numbers, not A5/A6. Leave right absent.|
|13 [ ] USB, left test|Connect Uno USB to Pi USB-A, power Pi via USB-C. Enabled agent starts on boot. No new signal connections.|Verify left response as below. Ignore right until connected. Stop agent, shut down, unplug both power leads.|
|14 [ ] OFF, right ultrasonic|Right `VCC` ← `+5`, `GND` ↔ `0V`, `TRIG` ← Uno **D8**, `ECHO` → Uno **D12** (5 V signals).|Repeat detached continuity and polarity checks. Verify no swapped TRIG/ECHO. Recheck rail isolation.|
|15 [ ] USB, paired test|Reconnect as in 13. No further wiring while powered.|Require both channels update independently. Both change together? Check labeling, mounting angle, reflections and cross-talk.|

For an optional rail check, attach insulated clips **OFF** on separate accessible test points, black `0V`, red `+5`. Set DC volts above 5 V. In USB state expect positive nominal 5 V within both modules' verified specs. Shut down and disconnect before moving clips. Stop on reversed polarity, sag, hot parts or reset. Never bridge pins with a probe. A multimeter cannot validate short trigger/echo pulses, USB data or Wi-Fi. Use diagnostics for those tests.

## D · Evidence and stop conditions

16. [ ] **USB, no rewiring.** Open Diagnostics. Confirm physical source, current age, firmware, disarmed and no rising serial errors. Aim one sensor squarely at a flat target, measure from its face. Capture multiple fresh samples at each distance. Repeat other channel. Log actual variation and discrepancy; no accuracy guaranteed. Remove target; other reflections may remain. Timeout must show invalid, never clear. Two front beams miss sides, rear and low/soft/angled hazards.
17. [ ] **USB, press rollers only.** Left and right separately: closed → open fault → closed. **OFF** before disconnecting just one NC lead; insulate it. Boot again; expect that side open. Return OFF before restoration. A ground short can hide a fault. These inputs cannot isolate power.
18. [ ] **Link tests.** With USB operating, `sudo systemctl stop tierra-agent` on Pi → expect stale/unavailable; `sudo systemctl start tierra-agent` → fresh pair only. Unplug the Uno USB cable alone (no signal changes), observe loss; reconnect to the same port and verify recovery without arming. If old values remain current, fail. Finish OFF. Keep all motor hardware isolated pending [ratings](02-power.md) and [commissioning review](03-drive.md).

|Date ___ / operator ___|Left|Right|
|---|---|---|
|30 cm readings / spread|___|___|
|60 cm readings / spread|___|___|
|Timeout / open circuit / press|___|___|
|USB loss / reconnect / age|___|___|
|Fault, correction, retest|___|___|
