# Decisions

- One FastAPI process owns one socket-bound lease. No stateful workers. Server-issued tickets bound delayed input; local deadlines bound motion. Stop invalidates tickets. Disconnect requires new login, claim and arm. Loopback HTTP for local development only; LAN clients trust a private CA. No cloud runtime.
- M1 uses 10 ms synthetic differential integration. Home axes +x forward, +y left, radians CCW. Estimate uses applied simulation ticks; collision and slip affect only demo truth and virtual ranges. The room and pier stay fixed even under a manual annotation overlay. No pose inference from two ranges; estimated progress can be entirely wrong. No physical boundary enforcement from a map.
- One SQLite file for simulated observations and map revisions. No physical history or prediction yet. Undo is an appended invalidation. Pickup is an explicit virtual interval, not a soil-depth or payload measurement.
- Pi 4 is a USB host and outgoing telemetry client. Diagnostic R3 has no actuation parser. Physical actuation, digging, unattended operation and conveyor are gated separately.
- The diagnostic protocol polls for each new pair rather than accepting buffered unsolicited readings. The same ticket must return through USB and the authenticated link. The PTY mode is explicitly synthetic. [Experiment ledger](experiments.md).
