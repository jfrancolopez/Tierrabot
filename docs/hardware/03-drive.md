# Signals and commissioning — disconnected

Only for confirmed 5 V Uno R3 and compatible active-high boards. [Manifest](../../protocol/uno.json) · [Uno](https://docs.arduino.cc/hardware/uno-rev3/) · [example, not identification](https://www.handsontec.com/dataspecs/module/BTS7960%20Motor%20Driver.pdf)

|Uno silkscreen|Direction / proposed connector|Budget|
|---|---|---|
|0 RX / 1 TX|USB serial only ↔ Pi USB-A via Uno USB|115200; no Pi GPIO|
|5 / 8 → TRIG; 6 / 12 ← ECHO|5 V HC-SR04 left / right insulated signal headers|digital polling, Timer0 retained for micros|
|A0 / A1 ← NC|5 V internal pull-up, COM → logic GND|NO isolated|
|9 / 10 → left RPWM / LPWM|future 5 V logic only|Timer1|
|3 / 11 → right RPWM / LPWM|future 5 V logic only|Timer2; D3 INT1 committed|
|4 → left, 7 → right|each to that module's R_EN + L_EN only if verified|default off; no high straps|
|2 / 13 / A2–A5|INT0 spare / LED / spare incl I²C|no Servo or tone|
|GND ↔ logic GND; VCC pending|shared signal reference only|verify logic VCC and current; R_IS/L_IS open until scaling known|

**Blocked** by input leakage/current per enable ___ polarity and thresholds ___ pull-down value/power ___ fanout ___ compatible logic source ___. Require external default-low at each enable through reset, floating cable, loss of USB and brownout. Verify resistance unpowered, then scope voltage against guaranteed LOW limit during startup/reset/disconnect with motor supply isolated. Diagnostic pins LOW after setup do not protect during reset. Photograph scope results ___.

**Power terminals:** [worksheet](02-power.md); no guessed assignment. Verify two of four reported BTS7960 modules (Walmart 13543522467) separately. Keep current out of USB, breadboards, signal returns and steel frame. Route paired supply/returns separately from echo/USB, clamp at entries, grommet steel, protect from bucket/sweep, label both ends. Use matched locking signal crimps or isolated switch lugs per [bench](01-bench.md); no high-current crimps until connector, conductor, die, pull and torque data verified. Isolate per power guide first.

**Unperformed gates, in order.** Stop at any failure, isolate, log fault and retest. Two front beams miss sides, rear, low, angled, soft and out-of-cone targets. No blind reverse. A software stop is not an emergency disconnect.

1. Motor-free diagnostics. Confirm markings, orientation, timing, both normally closed loops and echo loss. Measure power-off wheel hub interface ___ ratio ___ clearance ___ diameter ___ track ___ caster bias ___. BESTSKY 12 V RS550 pair (Walmart 21037458802): 40,000 RPM and 1.2 cm opening do not specify output RPM, torque or fit.
2. Later reviewed software and power approval only: wheels lifted and chassis restrained; prove default off, cutoff and both link watchdogs before intentional output. Secure one motor on a limited source; measure direction, hub RPM, minimum reliable setting, lag, thermal and coast. Repeat separately then dual lifted drive. Scope worst-case end-to-end shutdown including reset, frozen processes and coast under load. Record margins ___.
3. Only after current protection, independent cutoff, stopping distance and coverage verified: supervised clear contained outdoor lane, empty chassis, then secured ballast increments. Require line of sight and clearance in every direction. Measure repeated straight and both pivot directions under separate surface, battery and load conditions.
4. [Detachable conveyor](build.md) independently guarded later. YIHOVY B0DSFRBCCK is one separate unassigned windshield wiper candidate (2004–2012 Colorado/Canyon; 88958223, 10379535, 25809218, 40-1062). Verify wiring, case/ground isolation, park circuit, reversibility, torque, output RPM, duty and continuous rotation independently. Leave disconnected.
