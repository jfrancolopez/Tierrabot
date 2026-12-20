# TierraBot | First bench session

Goal: see two distances and two bumper states on the LAN dashboard without turning a motor. This is a build plan, not a record of tested hardware. The steps that use firmware and the website depend on the repository implementation. Start with steps 1–4 while it builds.

Print locally. [Frozen R3 manifest](../../protocol/uno.json). Stop on any mismatch.
Photo IDs: Uno front/back ___ modules L/R ___ switch terminals ___ harness ___
Continuity L/R ___ rail isolation ___ USB identity ___ build ___
30 cm L/R ___ 60 cm L/R ___ timeout ___ switch open ___ USB loss ___ reconnect ___

## 1. Lay out the parts — ready

- One spare Pi 4 Model B, microSD card, known-good 5 V/3 A USB-C Pi supply and a USB data cable matching your Uno. Check that the boxed Pi is actually available. Do not repurpose an active home server.
- One 5 V ATmega328P Uno R3, two of the five HC-SR04 modules and two of the seven roller microswitches. Verify markings before use. Set aside two BTS7960 modules, disconnected.
- Use insulated female jumpers for sensor headers and suitable locking connectors for switches. A breadboard may distribute low-current logic rails only. Check for split rails. No soldering is required if you have compatible leads and terminals.
- Leave the V20 detached, bare adapter leads individually insulated, motors disconnected and conveyor off the bench. Never use the spare mains supply with questionable protective earth.

## 2. Check the Uno and USB cable — requires [software](../robot.md), Pi home directory

Boot the Pi on its own supply with Raspberry Pi OS Lite 64-bit, home Wi-Fi and SSH keys. Use a unique hostname. In a Pi terminal run the following before and after connecting the Uno to a USB-A port.

~~~sh
lsusb
ls -l /dev/serial/by-id/ /dev/serial/by-path/
~~~

Look for a new serial device. Some clones lack a unique ID. Prefer by-id when unique, otherwise use by-path with a labeled USB port. No new device usually means a charge-only cable, port or board problem. Do not connect a second Uno power source. Disconnect USB before changing any wiring. Check for unknown firmware before attaching sensors. Flash the reviewed, motor-disabled diagnostic firmware with all peripherals disconnected when available.

## 3. Wire the bumpers with USB unplugged — ready after COM/NC measurement; attach after flash

Use a meter in continuity mode on each disconnected switch. COM and NC should conduct at rest and open when pressed. Connect left COM to Uno GND and left NC to A0. Right COM goes to GND and right NC to A1. Leave NO insulated. Configure A0 and A1 as digital INPUT_PULLUP. Expect LOW at rest, HIGH when pressed or unplugged. A short to ground can hide a fault. This circuit is a diagnostic input, not an emergency power cutoff.

If the switches have solder lugs, cut and label two insulated low-current leads per switch. Slide on heat shrink first. With no power present, lightly tin stripped ends and solder one lead each to the verified COM and NC lugs. Avoid heat damage to the switch. Let cool, inspect for bridges, tug gently, insulate each lug separately and strain-relieve the cable. Use matching crimp receptacles for quick-connect tabs. Terminate the Uno end on a removable connector or shield. Do not solder onto Uno sockets, Pi pads or battery tabs.

## 4. Connect the sensors one at a time — blocked by markings, isolation check and flash

Check module markings against the actual 5 V HC-SR04 board. Use printed signal names, not connector position or wire color. Unplug USB before every wiring change.

| Module pin | Front left to Uno | Front right to Uno |
|---|---|---|
| VCC | 5V logic rail | 5V logic rail |
| GND | GND | GND |
| TRIG | D5 | D8 |
| ECHO | D6 | D12 |

Check for shorts between 5 V and GND before reconnecting. Keep 5 V echo lines off Pi GPIO. Test left alone in diagnostics, then add right. Alternate pings at least 65 ms apart globally, bound echo waits and mark missing readings invalid. Face a flat target at measured 30 cm and 60 cm and confirm the correct channel changes. Log deviations and check that loss of echo never reports a clear path. Sensors are experimental and have blind spots.

## 5. Prove the software chain — requires software

Use the generated repository runbook for commands. Open the simulator first. Then select the separate read-only bench configuration, connect the Pi agent to the LAN server and verify the matching protocol version. Check live timestamps, board identity, two ranges and two switch states. Press and release each switch, unplug one switch, remove USB and stop the agent. Confirm faults, stale telemetry and disabled outputs. No operation should enable a driver. Reconnect and confirm no automatic arming. Record real results separately from simulation.

## 6. Reserve these signals for future driver tests only — blocked by enable measurements

Proposed pin plan for a confirmed Uno R3 and two compatible active-high BTS7960 boards. Do not connect motor power in this session.

| Uno resource | Future use |
|---|---|
| D9 / D10 | Left RPWM / LPWM |
| D3 / D11 | Right RPWM / LPWM |
| D4 | Left board R_EN and L_EN together, subject to input validation |
| D7 | Right board R_EN and L_EN together, subject to input validation |
| D0 / D1 | USB serial only |
| D2 / D13 | Spare / onboard LED |
| A2–A5 | Reserve for expansion |

Verify both enable input currents, logic voltage, buffer polarity and external default-off pull-downs before using a shared enable per board. Do not tie enables permanently high. Verify the driver logic supply budget and shared signal reference. Keep motor current out of USB, logic ground wiring and breadboards. Leave current-sense outputs disconnected until their range and scaling are verified. No Servo or tone timer conflicts. Confirm the firmware pin table matches this revision before wiring.

## 7. Battery gate for a later session — blocked by load and protection data

Treat the V20 slide adapter as raw pack voltage until proven otherwise. A fuse and rocker do not establish voltage regulation, overload protection for every branch or cell undervoltage protection. Do not attach it to the Uno, Pi, motors or drivers for the 12 V build. A 65 W PD label does not identify converter direction, output negotiation or startup capability.

Record the exact pack model and Ah, adapter model, polarity, fuse and switch ratings, supported discharge protections, wire sizes and connector ratings. Check manufacturer compatibility with the intended use. Use a manufacturer-approved battery system if protections cannot be established. Do not open the pack, bypass protections or charge through the slide adapter.

Future design needs independent protected logic and drive branches. Verify a regulated Pi-compatible USB-C supply under USB load, a motor-rated 12 V converter with documented surge and regenerative-energy handling, independently accessible DC motor disconnect and correctly coordinated protection. Size from confirmed motor current, starting transients, thermal limits, wire length and branch ratings. Do not deliberately stall motors to obtain missing specifications. The spare 25 A fuse and advertised 43 A driver figure are not design values. Test with a current-limited supply and qualified review before connecting a high-current pack.

## References

- [Pi 4 specifications](https://www.raspberrypi.com/products/raspberry-pi-4-model-b/specifications/)
- [Pi Zero W](https://www.raspberrypi.com/products/raspberry-pi-zero-w/)
- [Arduino Uno R3](https://docs.arduino.cc/hardware/uno-rev3/)
- [Example driver pinout, verify board revision](https://www.handsontec.com/dataspecs/module/BTS7960%20Motor%20Driver.pdf)
- [Motor bus regeneration](https://www.pololu.com/category/249/shunt-regulators)
- [Craftsman V20 voltage note](https://www.craftsman.com/en-us/product/cmgl200b/v20-standard-glue-gun)
