# Power hold point — no pack connection

**Ready:** photograph both faces and copy model numbers privately. **Blocked:** every blank below requires a measured value or matching manufacturer evidence and review. Do not probe an unknown live adapter or deliberately stall a motor. Leave loose leads individually insulated.

|Branch / photo ID|Source → destination (future function only)|Evidence and limits to fill|
|---|---|---|
|Pi ___|known regulated 5 V/3 A USB-C supply → Pi → USB data + power → bare Uno|Pi input min/max under USB load ___ Pi peak ___ Uno + both sensors ___ USB port budget ___|
|V20 ___|18 V nominal pack, detached → adapter unassigned|pack model/Ah ___ approved use ___ full/low V ___ discharge/temperature protection ___ documented low-voltage cutoff location and threshold ___|
|Adapter ___|no assumed output function|part ___ polarity ___ regulation ___ fuse type/rating/interrupt capacity ___ DC switch rating ___ conductor material/section ___ length ___ connector limit ___|
|Drive ___|concept: independently protected regulated 12 V motor branch|converter input range ___ continuous/peak and duration ___ efficiency ___ reverse energy/braking clamp capacity ___ bus transient maximum ___ thermal test ___|
|L / R ___|one verified driver per RS550, never parallel|motor rated/stall data ___ measured startup/time ___ running under load ___ driver logic and current limits ___ temperature/duty ___ cooling ___|
|Protection ___|independent accessible DC motor isolation and per-branch protection|fault current ___ disconnect DC breaking rating ___ fuse curves ___ wiring ampacity/drop ___ crimp/tool and torque spec ___ coast time/distance ___|

Compute each branch watts = volts × continuous amps; sum both motors at simultaneous start separately with duration. Bound source current by sum of branch watts / respective minimum efficiencies / minimum source voltage. Check continuous and transient margins including connectors, return conductors, enclosure heat and regeneration. Fuse to protect the weakest conductor/component with coordination verified against startup curves. Unknown = stop, not zero.

**No high-current terminals assigned.** Do not infer supply vs motor from connector location. Record verified board drawing URL ___ revision ___ supply +/- markings ___ motor +/- markings ___ before publishing any terminal assignment. A fuse, rocker, advertised 43 A, loose 25 A fuse or 65 W PD label proves none of the above. No L298N, relay modules, breadboard supplies, UPS HAT, unknown PD/USB boards or suspect mains supply in the motor system. Never open, bypass or charge through an adapter. Use an approved battery system if protections cannot be established.

**Isolation every time:** software stop, disarm, open independent disconnect if fitted, remove and secure all sources including USB, restrain wheels and moving parts, wait manufacturer discharge time, verify zero energy with a proven meter before handling. No hot wiring, welding or soldering. Stop on heat, odor, damaged insulation, poor earth, wrong polarity or unknown ratings. Current-limited bench evaluation and qualified review precede any pack decision. [References](01-bench.md#references).
