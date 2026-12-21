# First session — print and tick

## 1. Linux server

- [ ] Requires software: follow [server](server.md) from repository root. Pass: authenticated SIMULATION and a stopped demo after Space. No hardware or purchases.
- [ ] Requires software: validate trusted HTTPS from both clients before [Pi setup](robot.md). Stop if trust or authentication fails.

## 2. Workbench

Start with the [18-step assembly sheet](hardware/00-assembly.md) and [printable signal diagram](hardware/bench.svg). The sheet sets the order; the bench reference below gives details.

- [ ] Ready: [bench §1](hardware/01-bench.md). Identify the spare Pi 4, Uno, two of five reported HC-SR04s and two of seven roller switches. Keep every power source unplugged for assembly.
- [ ] Ready: §3 continuity and insulated switch leads. §4 prepare labeled jumpers only. **Blocked** from attaching until 5 V ATmega328P R3, module markings, rail isolation and diagnostic flash verified.
- [ ] Requires software: §2 USB identification with bare Uno; flash via [robot](robot.md). Unplug before attaching §3 then §4 one channel at a time.
- [ ] Requires software: §5 two measured targets and link-loss checks. Fail closed on mismatches. Record private observations below.
- [ ] Blocked: §§6–7 and [drive](hardware/03-drive.md) until [ratings worksheet](hardware/02-power.md) and cutoff tests complete. [Frame sketches](hardware/build.md).

Reported orders to verify on arrival: two RS550 gearboxes, four BTS7960 boards and separate wiper candidate. Ratings unverified. Reserve Pi 5, Mega, Nano, Pico, ESP, JSN, IR, extra modules and kit. Zero W v1.1 USB needs OTG host, ARMv6 packages and 2.4 GHz; no GPIO header needed. Prefer Pi 4 USB-A and dual-band.
