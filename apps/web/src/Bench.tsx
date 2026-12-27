import { useState } from "react";
import type { State } from "./types";
function Diagram({ ranges }: { ranges: (number | null)[] }) {
  return (
    <svg
      viewBox="0 0 320 130"
      className="diagram"
      aria-label="Front distance indicators"
    >
      <path d="M60 122V94H260V122" fill="#324855" stroke="#7394a6" />
      {ranges.map((d, i) => (
        <g key={i} transform={`translate(${i ? 218 : 102},90)`}>
          <path d="M-16 12V-3H16V12Z" fill="#a3beca" />
          <path d="M0 -6V-74" stroke="#476171" strokeWidth="6" />
          {d !== null && (
            <path
              d={`M0 -6v-${Math.max(2, Math.min(d / 400, 1) * 68)}`}
              stroke="#57e2bf"
              strokeWidth="6"
            />
          )}
          <text x="12" y="-37" fill="#e8f4f6" fontSize="13">
            {d == null ? "—" : `${d} cm`}
          </text>
          <text x="-4" y="30" fill="white" fontSize="12">
            {i ? "R" : "L"}
          </text>
        </g>
      ))}
    </svg>
  );
}
function Checklist() {
  return (
    <section>
      <h2>Readiness checklist</h2>
      {[
        "Drivers, motors and V20 disconnected",
        "Uno R3 and sensor voltage verified",
        "Power off for wiring · rails checked",
        "Both NC switches tested",
        "30 / 60 cm targets verified",
        "USB and Wi-Fi loss / recovery tested",
      ].map((v) => (
        <label key={v}>
          <input type="checkbox" />
          {v}
        </label>
      ))}
      <p>Local notes only. No actuation capability.</p>
    </section>
  );
}
export default function Bench({ s }: { s: State }) {
  const t = s.sample;
  const [tests, save] = useState<
    { at: number; target: number; side: string; actual: number | null }[]
  >([]);
  const [target, setTarget] = useState(30);
  const synthetic = s.mode === "emulation";
  if (s.mode === "simulation")
    return (
      <main className="diagnostics">
        <section>
          <h2>Synthetic feedback · Simulator only</h2>
          <p>
            No Pi or Uno connected to simulation. Use read-only bench mode for
            physical tests.
          </p>
          <Diagram ranges={s.ranges} />
          <p>Left / right · centimetres · — means no echo</p>
          <p>
            Last sample {new Date(s.sampled * 1000).toLocaleTimeString()} · v
            {s.v} · {s.version}
          </p>
        </section>
        <Checklist />
      </main>
    );
  const online = s.connected !== null;
  return (
    <main className="diagnostics">
      <section>
        <h2>BENCH DIAGNOSTICS</h2>
        <strong>
          {synthetic ? "SIMULATION · Synthetic PTY" : "PHYSICAL HARDWARE · USB"}
        </strong>
        <p>Read only · Disarmed · No motor commands</p>
        {!t && <h2 role="alert">Stale / unavailable</h2>}
        <dl>
          <dt>Server</dt>
          <dd>Connected · v{s.v}</dd>
          <dt>Robot</dt>
          <dd>{t ? "Online" : "DISCONNECTED"}</dd>
          <dt>{synthetic ? "Test agent" : "Pi agent"}</dt>
          <dd>{online ? `Online ${s.connected!.toFixed(1)} s` : "Offline"}</dd>
          <dt>{synthetic ? "Virtual Uno" : "Arduino USB"}</dt>
          <dd>{s.serial}</dd>
          <dt>Firmware</dt>
          <dd>{t?.build ?? "Unknown"}</dd>
          <dt>Protocol</dt>
          <dd>{t ? "Compatible · R1/T1" : "Awaiting valid pair"}</dd>
          <dt>Pi uptime</dt>
          <dd>{s.uptime == null ? "Not reported" : `${s.uptime} s`}</dd>
          <dt>Last agent heartbeat</dt>
          <dd>
            {s.heartbeat
              ? new Date(s.heartbeat * 1000).toLocaleTimeString()
              : "—"}
          </dd>
          <dt>Last pair age</dt>
          <dd>{s.age == null ? "—" : `${s.age.toFixed(2)} s`}</dd>
          <dt>Poll round trip</dt>
          <dd>{s.latency == null ? "—" : `${s.latency} ms`}</dd>
          <dt>Serial errors</dt>
          <dd>{s.serialErrors}</dd>
          <dt>Invalid frames</dt>
          <dd>{s.invalidFrames}</dd>
          <dt>Agent reconnects</dt>
          <dd>{s.reconnects}</dd>
          <dt>Pair recoveries</dt>
          <dd>{s.recoveries}</dd>
        </dl>
        <p>Last error · {s.lastError ?? "None"}</p>
        <p>
          Round trip includes acquisition. Errors count failed polls. Counters
          reset on server restart.
        </p>
      </section>
      <section>
        <h2>Live sensor test</h2>
        <Diagram ranges={t?.ranges ?? [null, null]} />
        <label>
          Measured target
          <select
            value={target}
            onChange={(e) => setTarget(Number(e.target.value))}
          >
            <option value={30}>30 cm</option>
            <option value={60}>60 cm</option>
          </select>
        </label>
        {["Left", "Right"].map((side, i) => {
          const d = t?.ranges[i] ?? null;
          return (
            <section key={side}>
              <h2>{side} front</h2>
              <b>
                {!t ? "Unknown" : d === null ? "Timeout / invalid" : `${d} cm`}
              </b>
              <p>
                Bumper: {!t ? "Unknown" : t.open[i] ? "FAULT · open" : "closed"}
                {t && s.unchanged?.[i] && (
                  <small>
                    Range unchanged for 20 polls · check target or sensor
                  </small>
                )}
              </p>
              <button
                disabled={!t}
                onClick={() =>
                  t &&
                  save(
                    [
                      { side, target, at: t.timestamp, actual: d },
                      ...tests,
                    ].slice(0, 20),
                  )
                }
              >
                Capture {side.toLowerCase()}
              </button>
            </section>
          );
        })}
        <p>Session notes only · last 20 captures</p>
        {tests.map((r, i) => (
          <p key={i}>
            {new Date(r.at * 1000).toLocaleTimeString()} · {r.side} at{" "}
            {r.target} cm:{" "}
            {r.actual === null
              ? "invalid"
              : `${r.actual} cm (Δ ${r.actual - r.target} cm)`}
          </p>
        ))}
        {tests.length > 0 && (
          <button onClick={() => save([])}>Clear captures</button>
        )}
      </section>
      <Checklist />
      <section>
        <h2>Link & sensor events</h2>
        {s.timeline.length === 0
          ? "Waiting for agent"
          : s.timeline.map((e, i) => (
              <p key={i}>
                {new Date(e.at * 1000).toLocaleTimeString()} · {e.text}
              </p>
            ))}
      </section>
    </main>
  );
}
