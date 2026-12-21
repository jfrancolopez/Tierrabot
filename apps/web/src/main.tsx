import { useEffect, useState, useRef } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Pose = [number, number, number];
type Mark = { kind: string; pose: Pose };
type Doc = {
  name: string;
  width: number;
  height: number;
  marks: Mark[];
  revision: number;
  source: string;
  time: number;
};
type Entry = {
  label: string;
  id: string;
  time: number;
  note: string;
  target: string;
  clearance: number | null;
};
type State = {
  v: number;
  version: string;
  latency: number | null;
  heartbeat: number | null;
  serial: string;
  serialErrors: number;
  reconnects: number;
  recoveries: number;
  timeline: { at: number; text: string }[];
  connected: number | null;
  sampled: number;
  age: number | null;
  sample: {
    build: string;
    timestamp: number;
    ranges: (number | null)[];
    open: boolean[];
  } | null;
  mode: string;
  ticket: string;
  epoch: string;
  driver: boolean;
  taken: boolean;
  armed: boolean;
  moving: string | null;
  active: number;
  pickup: boolean;
  doc: Doc;
  names: string[];
  events: Entry[];
  pose: Pose;
  truth: Pose;
  trail: Pose[];
  ranges: (number | null)[];
  result: string;
  last: unknown;
  fault: string;
};
type Send = (op: string, fields?: object) => void;
const dirs: Record<string, string> = {
  arrowup: "forward",
  w: "forward",
  arrowdown: "reverse",
  s: "reverse",
  arrowleft: "left",
  a: "left",
  arrowright: "right",
  d: "right",
};
const labels = [
  "Bucket full",
  "Emptied",
  "At reference",
  "Stuck",
  "Pass complete",
];
function World({ s, center }: { s: State; center: boolean }) {
  const { width: w, height: h, marks } = s.doc;
  const size = Math.max(w, h),
    k = size / 7;
  let line: Pose[] = [];
  const lines = marks.map(({ kind, pose }, i) => {
    if (["marker", "home"].includes(kind)) return null;
    if (kind === "close") {
      line = [];
      return null;
    }
    line.push(pose);
    const path =
      marks.slice(i + 1).find((m) => !["marker", "home"].includes(m.kind))
        ?.kind === "close"
        ? [...line, line[0]]
        : line;
    return (
      <polyline
        key={i}
        points={path.map(([x, y]) => `${x},${y}`).join(" ")}
        stroke={kind === "boundary" ? "#ffbe55" : "#ff7878"}
        strokeWidth={0.03 * k}
        fill="none"
      />
    );
  });
  const [x, y, a] = s.pose;
  return (
    <svg
      aria-label="Estimated path and markers"
      viewBox={
        center
          ? `${x - size / 2} ${-y - size / 2} ${size} ${size}`
          : `${-k / 3} ${-h - k / 3} ${w + k * 0.66} ${h + k * 0.66}`
      }
    >
      <defs>
        <pattern
          id="grid"
          width="0.5"
          height="0.5"
          patternUnits="userSpaceOnUse"
        >
          <path
            d="M0 .5V0H.5"
            fill="none"
            stroke="#405764"
            strokeWidth=".012"
          />
        </pattern>
      </defs>
      <g transform="scale(1,-1)">
        <rect
          width={w}
          height={h}
          fill="url(#grid)"
          stroke="#91b0ba"
          strokeWidth={0.025 * k}
        />
        {s.doc.source === "demo" && (
          <rect x="2" y="3" width=".6" height=".6" fill="#909faa" />
        )}
        {lines}
        <polyline
          points={s.trail.map(([x, y]) => `${x},${y}`).join(" ")}
          stroke="#4fe1bd"
          strokeWidth={0.045 * k}
          fill="none"
        />
        {marks.map(
          (m, i) =>
            m.kind !== "close" && (
              <circle
                key={i}
                cx={m.pose[0]}
                cy={m.pose[1]}
                r={0.075 * k}
                fill={m.kind === "home" ? "white" : "#ffbc56"}
              />
            ),
        )}
        <g transform={`translate(${x} ${y}) rotate(${(a * 180) / Math.PI})`}>
          <circle r=".26" fill="#54edc4" opacity=".3" />
          <path d="M.29 0L-.18 .19L-.1 0L-.18 -.19Z" fill="#62ffd6" />
        </g>
      </g>
    </svg>
  );
}
function Maps({ s, send }: { s: State; send: Send }) {
  const d = s.doc;
  return (
    <details>
      <summary>
        Map tools · {d.name} / r{d.revision || "draft"}
      </summary>
      {!s.driver && <p>Take control to edit or load a map.</p>}
      <fieldset disabled={!s.driver || !!s.moving}>
        <form
          key={`${d.name}${d.revision}${d.time}`}
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            send("save", {
              name: f.get("name"),
              width: Number(f.get("width")),
              height: Number(f.get("height")),
            });
          }}
        >
          <label>
            Name
            <input required name="name" defaultValue={d.name} />
          </label>
          {(["width", "height"] as const).map((t) => (
            <label key={t}>
              {t} (m)
              <input
                type="number"
                min=".1"
                max="100"
                step="any"
                name={t}
                defaultValue={d[t]}
              />
            </label>
          ))}
          <button>Save rectangle & marks</button>
        </form>
        {s.names.map((name) => (
          <button key={name} onClick={() => send("load", { name })}>
            Load {name}
          </button>
        ))}
        <p>Overlay only. Simulated ranges always use the demo room.</p>
        {["marker", "boundary", "exclusion", "close", "home"].map((kind) => (
          <button key={kind} onClick={() => send("mark", { kind })}>
            {kind}
          </button>
        ))}
        <button onClick={() => send("undo")}>Undo mark</button>
        <button onClick={() => send("align")}>
          Confirm alignment to home + heading
        </button>
      </fieldset>
      <button
        onClick={() => {
          const a = document.createElement("a");
          a.href = URL.createObjectURL(
            new Blob([JSON.stringify(d)], { type: "application/json" }),
          );
          a.download = "map.json";
          a.click();
          setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        }}
      >
        Export JSON
      </button>
      <label>
        Import draft
        <input
          type="file"
          disabled={!s.driver || !!s.moving}
          accept=".json"
          onChange={async (e) => {
            const f = e.target.files?.[0];
            if (f)
              try {
                if (f.size > 26000) throw Error();
                send("import", { document: JSON.parse(await f.text()) });
              } catch {
                alert("Invalid or oversized JSON");
              }
          }}
        />
      </label>
    </details>
  );
}
function Teach({ s, send }: { s: State; send: Send }) {
  const invalid = new Set(
    s.events.filter((e) => e.label === "Undo").map((e) => e.target),
  );
  const latest = s.events.find((e) => e.label !== "Undo" && !invalid.has(e.id));
  const tap = useRef({ label: "", time: 0 });
  function record(label: string, extra = {}) {
    if (
      tap.current.label === label &&
      performance.now() - tap.current.time < 450
    ) {
      if (label === "Stuck" || label === "Bucket full") send("stop");
      return;
    }
    tap.current = { label, time: performance.now() };
    send("event", { id: crypto.randomUUID(), label, ...extra });
  }
  return (
    <section>
      <h2>
        Teach <small>{s.active.toFixed(1)} s active</small>
      </h2>
      <div className="wrap">
        {labels.map((l) => (
          <button
            key={l}
            disabled={!s.driver && !["Bucket full", "Stuck"].includes(l)}
            onClick={() => record(l)}
          >
            {l}
          </button>
        ))}
        <button
          disabled={!latest || !s.driver}
          onClick={() => record("Undo", { target: latest?.id })}
        >
          Undo label
        </button>
      </div>
      <p>Latest · {s.events[0]?.label ?? "—"}</p>
      {s.driver && latest?.label === "At reference" && !s.moving && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const f = new FormData(e.currentTarget);
            record("Reference detail", {
              target: latest.id,
              note: f.get("note"),
              clearance: f.get("gap") ? Number(f.get("gap")) : null,
            });
          }}
        >
          <input required placeholder="Feature name" name="note" />
          <input
            placeholder="Clearance (m)"
            name="gap"
            type="number"
            min="0"
            step="any"
          />
          <button>Attach</button>
        </form>
      )}
      <button disabled={!s.driver || !s.armed} onClick={() => send("pickup")}>
        Virtual pickup: {s.pickup ? "on" : "off"}
      </button>
      <details>
        <summary>Preparation & timeline</summary>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            record("Preparation", {
              note: new FormData(e.currentTarget).get("note"),
            });
          }}
        >
          <textarea
            disabled={!s.driver}
            required
            name="note"
            maxLength={300}
            placeholder="Debris, soil, flagged obstacles, changes since last run"
          />
          <button disabled={!s.driver}>Log preparation</button>
        </form>
        {s.events.map((e) => (
          <p
            key={e.id}
            style={{ textDecoration: invalid.has(e.id) ? "line-through" : "" }}
          >
            {new Date(e.time * 1000).toLocaleTimeString()} · {e.label} {e.note}{" "}
            {e.clearance != null && `${e.clearance} m`}
          </p>
        ))}
      </details>
    </section>
  );
}
function Drive({ s, send }: { s: State; send: Send }) {
  const [hold, setHold] = useState(false),
    [ms, setMs] = useState(200),
    [cap, setCap] = useState(35),
    [center, setCenter] = useState(false);
  const active = useRef<{ key: string; dir: string } | null>(null);
  const keys = useRef(new Set<string>());
  const ready = s.driver && s.armed;
  function cancel(stop = false) {
    active.current = null;
    if (s.driver || stop) send(stop ? "stop" : "cancel");
  }
  function press(key: string, dir: string) {
    if (!ready) return;
    if (active.current) {
      if (active.current.dir !== dir) cancel();
      return;
    }
    active.current = { key, dir };
    send("motion", { direction: dir, ms, cap, hold });
  }
  function release(key: string) {
    if (active.current?.key === key) {
      active.current = null;
      if (hold) cancel();
    }
  }
  useEffect(() => {
    if (!ready) active.current = null;
    if (!hold || !ready) return;
    const timer = setInterval(() => {
      if (active.current && !document.hidden)
        send("renew", { direction: active.current.dir });
    }, 90);
    return () => clearInterval(timer);
  }, [hold, ready]);
  useEffect(() => {
    function lost() {
      keys.current.clear();
      cancel();
    }
    function down(e: KeyboardEvent) {
      const k = e.key.toLowerCase();
      if (k === " " || k === "escape") {
        if (!(e.target as HTMLElement)?.closest?.("input,textarea"))
          e.preventDefault();
        cancel(k === " ");
        return;
      }
      if (
        e.metaKey ||
        e.ctrlKey ||
        e.altKey ||
        (e.target as HTMLElement)?.closest?.(
          "input,textarea,select,dialog,[contenteditable]",
        )
      )
        return;
      if (dirs[k]) e.preventDefault();
      if (e.repeat || keys.current.has(k)) return;
      keys.current.add(k);
      if (dirs[k]) press(k, dirs[k]);
      const kind = (
        {
          m: "marker",
          b: "boundary",
          x: "exclusion",
          c: "close",
          h: "home",
        } as Record<string, string>
      )[k];
      if (kind && s.driver) send("mark", { kind });
      if (k === "u" && s.driver) send("undo");
      if (k === "f") setCenter((v) => !v);
      if (["+", "=", "-"].includes(k)) {
        if (active.current || s.moving) cancel();
        setCap((v) => Math.max(5, Math.min(100, v + (k === "-" ? -5 : 5))));
      }
    }
    function up(e: KeyboardEvent) {
      const k = e.key.toLowerCase();
      keys.current.delete(k);
      release(k);
    }
    window.addEventListener("keydown", down);
    window.addEventListener("keyup", up);
    window.addEventListener("blur", lost);
    window.addEventListener("pagehide", lost);
    document.addEventListener("visibilitychange", lost);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      window.removeEventListener("blur", lost);
      window.removeEventListener("pagehide", lost);
      document.removeEventListener("visibilitychange", lost);
    };
  });
  return (
    <main>
      <section className="world">
        <h2>
          {s.doc.source === "demo" ? "Demo room" : "Manual overlay"}{" "}
          <small>
            {s.doc.width} × {s.doc.height} m
          </small>
        </h2>
        <World s={s} center={center} />
        <p>
          Estimate · {s.pose[0].toFixed(2)}, {s.pose[1].toFixed(2)} m ·{" "}
          {(((s.pose[2] * 180) / Math.PI) % 360).toFixed(0)}°
        </p>
        <button disabled={!s.driver || !!s.moving} onClick={() => send("mark")}>
          ＋ Marker
        </button>
        <button onClick={() => setCenter(!center)}>
          {center ? "Fit" : "Center"}
        </button>
      </section>
      <section className="console">
        <h2>
          {s.driver ? "You drive" : s.taken ? "Observer" : "Unclaimed"}{" "}
          <small>{s.moving || s.result}</small>
        </h2>
        <div className="wrap">
          <button
            disabled={(s.taken && !s.driver) || s.armed}
            onClick={() => send(s.driver ? "release" : "take")}
          >
            {s.driver ? "Release" : "Take control"}
          </button>
          <button
            disabled={!s.driver}
            onClick={() => (s.armed ? cancel(true) : send("arm"))}
          >
            {s.armed ? "Disarm" : "Arm"}
          </button>
          <button
            onClick={() => {
              cancel();
              setHold(!hold);
            }}
          >
            Mode: {hold ? "Hold" : "Step"}
          </button>
        </div>
        <label>
          Cap {cap}%{" "}
          <input
            type="range"
            min="5"
            max="100"
            step="5"
            value={cap}
            onChange={(e) => {
              if (s.moving || active.current) cancel();
              setCap(+e.target.value);
            }}
          />
        </label>
        {!hold && (
          <label>
            Pulse {ms} ms
            <input
              type="range"
              min="50"
              max="500"
              step="10"
              value={ms}
              onChange={(e) => setMs(+e.target.value)}
            />
          </label>
        )}
        <div className="pad">
          {["forward", "left", "reverse", "right"].map((d, i) => (
            <button
              key={d}
              disabled={!ready}
              aria-label={d}
              onPointerDown={(e) => {
                e.currentTarget.setPointerCapture(e.pointerId);
                press("p" + e.pointerId, d);
              }}
              onPointerUp={(e) => release("p" + e.pointerId)}
              onPointerCancel={() => cancel()}
              onLostPointerCapture={(e) => {
                if (active.current?.key === "p" + e.pointerId) cancel();
              }}
              onClick={(e) => {
                if (e.detail === 0 && !hold) {
                  press("click", d);
                  release("click");
                }
              }}
            >
              {["↑", "↶", "↓", "↷"][i]}
            </button>
          ))}
        </div>
        <div className="ranges">
          {s.ranges.map((v, i) => (
            <span key={i}>
              Front {i ? "R" : "L"} · {v == null ? "No echo" : `${v} cm`}
            </span>
          ))}
        </div>
      </section>
      <Teach s={s} send={send} />
      <section>
        <Maps s={s} send={send} />
        <details>
          <summary>Engineering · synthetic</summary>
          <label>
            Fault{" "}
            <select
              disabled={!s.driver || !!s.moving}
              value={s.fault}
              onChange={(e) => send("fault", { fault: e.target.value })}
            >
              {["normal", "slip", "blocked"].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </label>
          <pre>
            Simulated range sample{" "}
            {new Date(s.sampled * 1000).toLocaleTimeString()}
            {"\n"}
            Truth (m, rad) {JSON.stringify(s.truth)}
            {"\n"}
            {JSON.stringify(s.last, null, 2)}
          </pre>
          <p>
            Arrows / WASD drive · Space stop · Esc cancel · M marker · H home ·
            B boundary · X exclusion · C close · U undo · ± cap · F center
          </p>
        </details>
      </section>
      <button
        className="stop"
        onPointerDown={() => cancel(true)}
        onClick={(e) => {
          if (!e.detail) cancel(true);
        }}
      >
        STOP · Space
      </button>
    </main>
  );
}
function Bench({ s }: { s: State }) {
  const t = s.sample;
  const [tests, save] = useState<
    { at: number; target: number; side: string; actual: number | null }[]
  >([]);
  const [target, setTarget] = useState(30);
  const synthetic = s.mode === "emulation";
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
          <dt>Agent reconnects</dt>
          <dd>{s.reconnects}</dd>
          <dt>Pair recoveries</dt>
          <dd>{s.recoveries}</dd>
        </dl>
        <p>
          Round trip includes acquisition. Errors count failed polls. Counters
          reset on server restart.
        </p>
      </section>
      <section>
        <h2>Live sensor test</h2>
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
function App() {
  const [s, set] = useState<State | null>(null),
    [notice, tell] = useState(""),
    [age, ageTo] = useState(0);
  const link = useRef<WebSocket | null>(null),
    last = useRef(0),
    seq = useRef(0),
    state = useRef<State | null>(null);
  function connect(key: string) {
    link.current?.close();
    const u = new URL("/ws", location.href);
    u.protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const w = new WebSocket(u);
    link.current = w;
    w.onopen = () => w.send(JSON.stringify({ v: 1, type: "hello", key }));
    w.onmessage = (e) => {
      if (link.current !== w) return;
      const msg = JSON.parse(e.data);
      if (msg.type === "telemetry") {
        last.current = performance.now();
        state.current = msg;
        set(msg);
        w.send(
          JSON.stringify({
            v: 1,
            type: "heartbeat",
            ticket: msg.ticket,
            epoch: msg.epoch,
          }),
        );
      } else if (msg.result !== "OK") tell(msg.result);
    };
    w.onclose = () => {
      if (link.current === w) {
        state.current = null;
        set(null);
        tell("Disconnected · check access key and server");
      }
    };
  }
  function send(op: string, fields = {}) {
    const w = link.current,
      v = state.current;
    if (w?.readyState === 1 && v)
      w.send(
        JSON.stringify({
          v: 1,
          epoch: v.epoch,
          ticket: v.ticket,
          seq: ++seq.current,
          op,
          ...fields,
        }),
      );
  }
  useEffect(() => {
    const t = setInterval(() => {
      if (state.current) {
        const a = performance.now() - last.current;
        ageTo(Math.round(a));
        if (a > 650) {
          state.current = null;
          set(null);
          link.current?.close();
          tell("No fresh server data");
        }
      }
    }, 100);
    return () => clearInterval(t);
  }, []);
  return (
    <>
      <header>
        <b>TierraBot</b>{" "}
        <strong>
          {!s
            ? "DISCONNECTED"
            : s.mode === "bench"
              ? "BENCH DIAGNOSTICS"
              : s.mode === "emulation"
                ? "SIMULATION · PTY"
                : "SIMULATION"}
        </strong>{" "}
        {s && (
          <span title={s.version}>
            Server {s.version.slice(0, 12)} · age {age} ms
          </span>
        )}
        <output role="status" onClick={() => tell("")}>
          {notice}
        </output>
      </header>
      {!s ? (
        <section className="login">
          <h1>Operator access</h1>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              tell("");
              connect(String(new FormData(e.currentTarget).get("key")));
            }}
          >
            <label>
              Access key
              <input type="password" name="key" required />
            </label>
            <button>Connect</button>
          </form>
        </section>
      ) : s.mode === "simulation" ? (
        <Drive s={s} send={send} />
      ) : (
        <Bench s={s} />
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
