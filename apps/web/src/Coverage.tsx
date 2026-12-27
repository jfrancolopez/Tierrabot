import { memo, useEffect, useState } from "react";
import type { Options, Send, State, XY, Plan } from "./types";
import { degrees, radians, units, type Unit } from "./units";
import { Num } from "./Fields";
import "./coverage.css";
import Design from "./Design";
import Placement from "./Placement";
function Matrix({
  values,
  apply,
}: {
  values: number[][];
  apply: (v: number[][]) => void;
}) {
  const [text, edit] = useState(JSON.stringify(values));
  function load(raw: string) {
    try {
      const rows = JSON.parse(raw);
      if (
        raw.length > 16000 ||
        !Array.isArray(rows) ||
        !rows.length ||
        rows.length > 64 ||
        rows.some(
          (r) =>
            !Array.isArray(r) ||
            !r.length ||
            r.length > 64 ||
            r.length !== rows[0].length ||
            r.some((v) => !Number.isFinite(v) || Math.abs(v) > 2),
        )
      )
        throw Error();
      edit(raw);
      apply(rows);
    } catch {
      alert(
        "Enter a rectangular JSON matrix in metres (±2 m), up to 64 × 64 and 16 KB.",
      );
    }
  }
  return (
    <>
      <label>
        Elevation matrix · bottom row first
        <textarea value={text} onChange={(e) => edit(e.target.value)} />
      </label>
      <button onClick={() => load(text)}>Apply matrix</button>
      <label>
        Import synthetic JSON
        <input
          type="file"
          accept=".json"
          onChange={async (e) => {
            const f = e.target.files?.[0];
            if (f) load(f.size <= 16000 ? await f.text() : "");
          }}
        />
      </label>
    </>
  );
}

const colours: Record<string, string> = {
  u: "#ffbf75",
  f: "#60ffd5",
  "1": "#30d89e",
  "2": "#4794fc",
  m: "#ffa832",
  x: "#9ba4ad",
  r: "#e55455",
};
for (let i = 0; i < 10; i++)
  colours["d" + i] = `hsl(${175 + i * 5} 92% ${91 - i * 6}%)`;
const pts = (points: XY[]) => points.map((p) => p.join(",")).join(" ");
const Heat = memo(function Heat({
  heat,
  grid,
  layer,
  depth,
  cut,
}: {
  heat: string;
  grid: Plan["grid"];
  layer: string;
  depth?: string;
  cut?: string;
}) {
  function code(i: number) {
    const c = heat[i];
    if (layer === "Coverage") return c;
    if (c === "r") return "r";
    if (layer === "Remaining depth") return "d" + depth?.[i];
    if (layer === "Excavated depth") return "d" + cut?.[i];
    if (layer === "Untouched" && !["1", "2"].includes(c)) return "u";
    if (layer === "Finished" && depth?.[i] === "0") return "f";
    if (layer === "Overlap" && c === "2") return c;
    if (layer === "Unreachable" && c === "x") return c;
    return ".";
  }
  const paths: Record<string, string> = {};
  for (let i = 0; i < heat.length;) {
    const x = i % grid.cols,
      y = Math.floor(i / grid.cols),
      key = code(i);
    let j = i + 1;
    while (j < heat.length && j % grid.cols && code(j) === key) j++;
    if (colours[key])
      paths[key] = (paths[key] || "") + `M${x} ${y}h${j - i}v1H${x}Z`;
    i = j;
  }
  return (
    <g transform={`scale(${grid.cell})`} opacity=".4">
      {Object.entries(paths).map(([key, d]) => (
        <path key={key} d={d} fill={colours[key]} />
      ))}
    </g>
  );
});
const Lines = memo(function Lines({
  plan,
  index,
}: {
  plan: Plan;
  index: number;
}) {
  return (
    <g>
      {plan.segments.map(([a, b, work, n], i) => {
        const angle = Math.atan2(b[1] - a[1], b[0] - a[0]);
        return (
          <g key={i} opacity={i < index ? 0.18 : 1}>
            <path
              d={`M${a}L${b}`}
              stroke={i === index ? "#fff" : work ? "#78dcc6" : "#d5aaed"}
              strokeDasharray={work ? undefined : ".05 .04"}
              strokeWidth={i === index ? 0.035 : 0.017}
            />
            <circle cx={a[0]} cy={a[1]} r=".025" fill="#c5d7e5" />
            {work && Math.hypot(a[0] - b[0], a[1] - b[1]) > 0.25 && (
              <path
                transform={`translate(${(a[0] + b[0]) / 2} ${(a[1] + b[1]) / 2}) rotate(${degrees(angle)})`}
                fill="#adffeb"
                d="M.08 0L-.055 .045V-.045Z"
              />
            )}
            {n !== plan.segments[i - 1]?.[3] && (
              <text
                transform={`translate(${a}) scale(1,-1)`}
                fill="#fff"
                fontSize=".18"
              >
                P{n}
              </text>
            )}
          </g>
        );
      })}
    </g>
  );
});
export function Overlay({
  s,
  o,
  vertices,
  preview,
  dirty,
  layer,
}: {
  s: State;
  o: Options;
  vertices: XY[];
  preview: number;
  dirty: boolean;
  layer: string;
}) {
  const plan = !dirty && s.plan,
    idx = s.mission?.index ?? 0;
  const xy: XY = [s.truth[0], s.truth[1]];
  const leg = plan && plan.segments[Math.floor(preview)];
  return (
    <>
      {plan && (
        <>
          <Heat
            heat={s.heat || plan.grid.base}
            grid={plan.grid}
            layer={layer}
            depth={s.depth}
            cut={s.cut}
          />
          <Lines plan={plan} index={idx} />
          <polyline
            points={pts([...(s.executed ?? []), xy])}
            fill="none"
            stroke="#fff"
            strokeWidth=".026"
          />
          <polyline
            points={pts([xy, ...(s.trip ?? [])])}
            fill="none"
            stroke="#ffa548"
            strokeDasharray=".09 .05"
            strokeWidth=".04"
          />
          {leg && (
            <circle
              fill="#fff"
              stroke="#1c3950"
              strokeWidth=".025"
              r=".1"
              cx={leg[0][0] + (leg[1][0] - leg[0][0]) * (preview % 1)}
              cy={leg[0][1] + (leg[1][1] - leg[0][1]) * (preview % 1)}
            />
          )}
        </>
      )}
      {o.boundary && (
        <polygon
          fill="none"
          stroke="#fff"
          strokeWidth=".035"
          points={pts(o.boundary)}
        />
      )}
      {o.restricted.map((ring, i) => (
        <polygon
          key={i}
          points={pts(ring)}
          fill="#ba3f4455"
          stroke="#f96767"
          strokeWidth=".025"
        />
      ))}
      <polyline
        fill="none"
        points={pts(vertices)}
        stroke="#ffa832"
        strokeWidth=".04"
      />
      {vertices.map(([x, y], i) => (
        <circle key={i} cx={x} cy={y} r=".05" fill="#ffa832" />
      ))}
      {o.station && (
        <g transform={`translate(${o.station})`}>
          <circle r=".13" fill="#ffd473" />
          <text
            textAnchor="middle"
            y=".05"
            fontSize=".16"
            transform="scale(1,-1)"
          >
            C
          </text>
        </g>
      )}
      <path
        transform={`translate(${xy}) rotate(${degrees(s.truth[2])})`}
        d={`M${o.offset} ${-o.width / 2}v${o.width}`}
        stroke="#ffdf84"
        strokeWidth=".05"
      />
    </>
  );
}

type Props = {
  s: State;
  send: Send;
  o: Options;
  unit: Unit;
  edit: (o: Options | null) => void;
  pendingScene: boolean;
  dirty: boolean;
  draw: string;
  setDraw: (mode: string) => void;
  vertices: XY[];
  setVertices: (v: XY[]) => void;
  preview: number;
  animate: (n: number) => void;
};
const strategies = [
  "compare",
  "parallel",
  "perimeter",
  "crosshatch",
  "cleanup",
];
export default function Coverage({
  s,
  send,
  o,
  unit,
  edit,
  pendingScene,
  dirty,
  draw,
  setDraw,
  vertices,
  setVertices,
  preview,
  animate,
}: Props) {
  const m = s.mission!,
    phase = s.phase,
    plan = s.plan,
    selected = plan?.routes[plan.selected];
  const [name, rename] = useState("First pass");
  const [submitted, submit] = useState("");
  useEffect(() => {
    if (submitted && submitted !== m.token) {
      submit("");
      edit(null);
    }
  }, [submitted, m.token, edit]);
  const busy = ["Planning", "Running", "Paused", "Waiting for bucket"].includes(
    phase,
  );
  const locked = busy || !s.driver || s.armed || !!s.moving;
  const changed = dirty || pendingScene || !!draw;
  const canChoose = phase === "Ready" && !locked && !changed && !s.paused;
  function chooseRoute(candidate: number) {
    if (!canChoose) return;
    animate(-1);
    ask(null);
    send("choose_route", { token: m.token, candidate });
  }
  const longest = Math.max(s.scene.width, s.scene.height);
  const diagramBox = `-3 -3 ${6 + (120 * s.scene.width) / longest} ${6 + (120 * s.scene.height) / longest}`;
  const factor = units[unit];
  const dist = (n: number) => (n / factor).toFixed(2) + ` ${unit}`;
  const area = (n: number) => (n / factor ** 2).toFixed(2) + ` ${unit}²`;
  const progress = plan ? (100 * m.covered) / plan.area : 0;
  const soil = m.terrain;
  const ground = o.terrain;
  const terrain = (patch: Partial<Options["terrain"]>) =>
    update({ terrain: { ...ground, ...patch } });
  function update(p: Partial<Options>) {
    edit({ ...o, ...p });
    animate(-1);
  }
  const [intent, ask] = useState<{
    op: string;
    question: string;
    token: string;
    phase: string;
  } | null>(null);
  useEffect(() => ask(null), [m.token, phase, s.driver, changed, s.armed]);
  function action(op: string, question?: string) {
    if (question) ask({ op, question, token: m.token, phase });
    else send(op, { token: m.token });
  }
  useEffect(() => {
    if (preview < 0 || !plan) return;
    const t = setTimeout(
      () =>
        animate(preview + 0.12 >= plan.segments.length ? -1 : preview + 0.12),
      40,
    );
    return () => clearTimeout(t);
  }, [preview, plan, animate]);
  function close(points: XY[], kind: string) {
    if (points.length < 4) {
      alert("Choose at least four vertices");
      return;
    }
    const ring = [...points, points[0]];
    update(
      kind === "Boundary"
        ? { boundary: ring }
        : { restricted: [...o.restricted, ring] },
    );
    setDraw("");
    setVertices([]);
  }
  function fromMarkers(kind: string) {
    const marks = s.doc.marks.filter(
      (m) => m.kind === kind || m.kind === "marker",
    );
    close(
      marks.map(({ pose: [x, y] }) => [x, y]),
      kind === "boundary" ? "Boundary" : "Exclusion",
    );
  }
  function numeric(key: keyof Options, title: string, length = false) {
    return (
      <Num
        key={key}
        title={title}
        unit={length ? unit : undefined}
        value={o[key] as number}
        set={(v) => update({ [key]: v })}
      />
    );
  }
  function toggle(key: keyof Options, title: string) {
    return (
      <label>
        {title}
        <input
          type="checkbox"
          checked={!!o[key]}
          onChange={(e) => update({ [key]: e.target.checked })}
        />
      </label>
    );
  }
  const advice = s.events.find(
    (e) =>
      [
        "Hard soil",
        "Missed area",
        "Stuck",
        "Excessive wheel slip",
        "Obstacle encountered",
      ].includes(e.label) &&
      e.scenario === s.scene.name &&
      !s.events.some((x) => x.label === "Undo" && x.target === e.id),
  );
  return (
    <details className="coverage">
      <summary>
        Coverage{" "}
        <small>
          {changed ? "Draft" : phase}
          {plan && !changed ? ` · ${progress.toFixed(1)}%` : ""}
        </small>
      </summary>
      {plan && !changed && (
        <div className="live-progress">
          <b>
            {phase} · {progress.toFixed(1)}% area
          </b>
          <progress
            aria-label="Work area covered"
            value={Math.min(progress, 100)}
            max={100}
          />
          <span>
            {area(Math.max(0, plan.area - m.covered))} remaining · Pass {m.lap}/
            {selected?.passes}
          </span>
          <span>
            Bucket {m.bucket.toFixed(1)} / {m.capacity.toFixed(1)} L
          </span>
          <button
            onClick={() =>
              document
                .querySelector("#execution")
                ?.scrollIntoView({ block: "center" })
            }
          >
            {phase === "Waiting for bucket"
              ? "Bucket actions"
              : "Mission controls"}
          </button>
        </div>
      )}
      <p>
        Simulation only ·{" "}
        {s.driver ? "Disarm before planning" : "Take control below to plan"}
      </p>
      {pendingScene && <strong>Save scenario edits first.</strong>}
      {m.error && <p role="alert">{m.error}</p>}
      <fieldset disabled={locked}>
        <label>
          Strategy
          <select
            value={o.strategy}
            onChange={(e) => update({ strategy: e.target.value })}
          >
            {strategies.map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
        <label>
          Repeat mode
          <select
            value={o.repeat}
            onChange={(e) => update({ repeat: e.target.value })}
          >
            {["nearest", "same", "reverse", "alternate", "missed"].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
        {numeric("passes", "Passes (1–10)")}
        {toggle("recovery", "Recover missed edges and shifted lanes")}
        <Placement s={s} send={send} scene={s.scene} options={o} />
        <details>
          <summary>Excavation · synthetic terrain</summary>
          <p>
            Elevation relative to zero, in metres. No physical survey or
            structural assessment. Changing terrain or work boundaries resets
            material history on generation.
          </p>
          <label>
            Surface
            <select
              value={ground.surface}
              onChange={(e) => terrain({ surface: e.target.value })}
            >
              {["flat", "slope", "hill", "depression", "uneven", "custom"].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          </label>
          {(["resolution", "target_depth", "relief"] as const).map((k) => (
            <Num
              key={k}
              title={
                {
                  resolution: "Cell side (m)",
                  target_depth: "Target below zero (m)",
                  relief: "Relief (m)",
                }[k]
              }
              value={ground[k]}
              set={(v) => terrain({ [k]: v })}
            />
          ))}
          {numeric("depth", "Nominal cut per pass", true)}
          {toggle("recut", "Excavate on each pass")}
          {ground.surface === "custom" && (
            <Matrix
              values={ground.elevations}
              apply={(elevations) => terrain({ elevations })}
            />
          )}
        </details>
        <Design s={s} send={send} o={o} />
        <details id="zone">
          <summary>Work zone & station</summary>
          <label>
            Zone name
            <input
              maxLength={40}
              value={o.zone}
              onChange={(e) => update({ zone: e.target.value })}
            />
          </label>
          <p>
            Use room or tap 4+ corners, then close. Keep structural exclusions
            in Map editor. Station C must have room to turn.
          </p>
          {["Boundary", "Exclusion", "Station"].map((v) => (
            <button
              key={v}
              onClick={() => {
                setDraw(v);
                setVertices([]);
              }}
            >
              Draw {v}
            </button>
          ))}
          {draw && (
            <div>
              {draw !== "Station" && (
                <button onClick={() => close(vertices, draw)}>
                  Close polygon
                </button>
              )}
              <button onClick={() => setVertices(vertices.slice(0, -1))}>
                Undo vertex
              </button>
              <button
                onClick={() => {
                  setVertices([]);
                  setDraw("");
                }}
              >
                Cancel drawing
              </button>
            </div>
          )}
          <button onClick={() => fromMarkers("boundary")}>
            Boundary from marks
          </button>
          <button onClick={() => fromMarkers("exclusion")}>
            Exclusion from marks
          </button>
          <button onClick={() => update({ boundary: null })}>Use room</button>
          <button
            disabled={!o.restricted.length}
            onClick={() => {
              if (confirm("Remove last planning exclusion?"))
                update({ restricted: o.restricted.slice(0, -1) });
            }}
          >
            Remove last exclusion
          </button>
          <button
            onClick={() => update({ station: [...s.truth.slice(0, 2)] as XY })}
          >
            Station here
          </button>
          <button onClick={() => update({ station: null, haul: false })}>
            Clear station
          </button>
        </details>
        <details>
          <summary>Tool & clearance</summary>
          {numeric("width", "Working width", true)}
          {numeric("offset", "Forward offset", true)}
          {numeric("overlap", "Overlap (0–0.8)")}
          {numeric("edge", "Wall clearance", true)}
          {numeric("margin", "Obstacle margin", true)}
          {numeric("turn_radius", "Maximum pivot radius", true)}
          <Num
            title="Lane angle °"
            min={0}
            max={179.99}
            value={degrees(o.angle)}
            set={(v) => update({ angle: radians(v) })}
          />
          {toggle("auto_angle", "Compare perpendicular lanes")}
          {numeric("target", "Target %")}
        </details>
        <details>
          <summary>Bucket assumptions</summary>
          {numeric("gallons", "US gallons")}
          {numeric("fill", "Usable fraction")}
          {numeric("depth", "Removal depth", true)}
          {numeric("efficiency", "Efficiency (0–1)")}
          {numeric("expansion", "Expansion factor")}
          {toggle("recut", "Remove soil again on repeats")}
          {toggle("haul", "Travel to collection station")}
          <p>
            Theoretical loose volume only. Changing a bucket never restarts
            motion.
          </p>
        </details>
        <details>
          <summary>Cost weights</summary>
          {Object.entries(o.weights).map(([k, v]) => (
            <Num
              key={k}
              title={k}
              value={v}
              min={0}
              max={100}
              set={(n) => update({ weights: { ...o.weights, [k]: n } })}
            />
          ))}
        </details>
        <button
          id="generate"
          className="primary"
          disabled={pendingScene || !!draw || s.paused}
          onClick={() => {
            send("plan", { options: o });
            submit(m.token);
            animate(-1);
          }}
        >
          {o.strategy === "compare" ? "Compare routes" : "Generate route"}
        </button>
        {dirty && <button onClick={() => edit(null)}>Discard edits</button>}
      </fieldset>
      {plan && selected && !changed && (
        <>
          <p>
            Projected {area(selected.covered)} / {area(plan.area)} work ·{" "}
            {((100 * selected.covered) / plan.reachable).toFixed(2)}% of{" "}
            {area(plan.reachable)} potential reach.
          </p>
          <details>
            <summary id="results">Uncovered area estimates</summary>
            <p>
              Some soil is too close to a wall or obstacle for the robot to
              turn. Changing lane direction may close other gaps. Keep the
              safety margins and exclusions in place.
            </p>
            {Object.entries(plan.losses).map(([key, value]) => (
              <p key={key}>
                {key}: {area(value)}
              </p>
            ))}
            <p>
              Alternative: missed by this route, swept by another checked
              candidate. Uncertain: inside the reach envelope but no candidate
              demonstrated a productive approach.
            </p>
          </details>
          {plan.gain < plan.area * 0.001 && (
            <p role="alert">
              Last pass adds under 0.1% of work area. Stop or change coverage
              strategy. Excavation may still need repeat cuts.
            </p>
          )}
          {soil && (
            <details open>
              <summary>Estimated excavation · synthetic</summary>
              <div className="numbers">
                <b>
                  {(soil.initial
                    ? (100 * soil.removed) / soil.initial
                    : 100
                  ).toFixed(2)}
                  % by volume
                </b>
                <span>
                  Area {progress.toFixed(1)}% of {area(plan.area)}
                </span>
                <span>Initial {soil.initial.toFixed(4)} m³</span>
                <span>Removed {soil.removed.toFixed(4)} m³</span>
                <span>Left {soil.remaining.toFixed(4)} m³</span>
                <span>Outside reach {soil.inaccessible.toFixed(4)} m³</span>
                <span>Finished {area(soil.finished)}</span>
                <span>
                  Working {(m.productive / s.scene.robot.speed).toFixed(1)} /{" "}
                  {(
                    (selected.distance - selected.empty) /
                    s.scene.robot.speed
                  ).toFixed(1)}{" "}
                  s estimated
                </span>
                <span>
                  Loose {(soil.removed * 1000 * o.expansion).toFixed(2)} L
                </span>
                <span>
                  Collected {(m.total / m.capacity).toFixed(2)} loads this run
                </span>
              </div>
            </details>
          )}
          <p>
            {plan.selected === 0
              ? "Recommended:"
              : `Selected #${plan.selected + 1}:`}{" "}
            <b>
              {selected.strategy} · {selected.angle.toFixed(1)}°{" "}
              {selected.reverse ? "←" : "→"}
            </b>{" "}
            · {selected.percent.toFixed(1)}% projected.{" "}
            {selected.percent < o.target ? "Below target." : ""}{" "}
            {plan.disconnected} disconnected regions. Pivot envelope{" "}
            {dist(plan.radius)}.
          </p>
          <p>
            Cost {selected.score.toFixed(3)} · lowest{" "}
            {plan.routes[0].score.toFixed(3)} among {plan.routes.length}{" "}
            candidates. Repeat travel saved vs same start:{" "}
            {dist(selected.saved)}.
          </p>
          <details>
            <summary id="compare">Route comparison</summary>
            <p>
              First pass · mint work, violet transit. Choose a route to check it
              on the map. #1 has the lowest cost.
            </p>
            <div className="route-gallery">
              {plan.routes.map((r, i) => {
                if (
                  i !== plan.selected &&
                  plan.routes.findIndex((x) => x.strategy === r.strategy) !== i
                )
                  return null;
                return (
                  <button
                    key={i}
                    aria-label={`Choose ${r.strategy} route ${i + 1}`}
                    aria-pressed={i === plan.selected}
                    disabled={!canChoose || i === plan.selected}
                    onClick={() => chooseRoute(i)}
                  >
                    <svg
                      viewBox={diagramBox}
                      aria-hidden="true"
                      fill="none"
                      strokeWidth="1.2"
                    >
                      <path stroke="#d5aaed" d={r.diagram[0]} />
                      <path stroke="#78dcc6" d={r.diagram[1]} />
                    </svg>
                    <b>
                      #{i + 1} {r.strategy}
                    </b>
                    <span>
                      {r.percent.toFixed(1)}% · {Math.round(r.duration)} s
                    </span>
                  </button>
                );
              })}
            </div>
            <div className="comparison">
              <table>
                <thead>
                  <tr>
                    {[
                      "Strategy",
                      "°",
                      "Area %",
                      "Distance",
                      "Empty",
                      "Turns",
                      "Time s",
                      "Overlap",
                      "Moves",
                      "Station",
                      "Cost",
                    ].map((x) => (
                      <th key={x}>{x}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {plan.routes.map((r, i) => (
                    <tr key={i} aria-selected={i === plan.selected}>
                      <td>
                        <button
                          aria-label={`Choose route ${i + 1}`}
                          disabled={!canChoose || i === plan.selected}
                          onClick={() => chooseRoute(i)}
                        >
                          #{i + 1} {r.strategy} {r.reverse ? "←" : "→"}
                        </button>
                      </td>
                      <td>{r.angle.toFixed(1)}</td>
                      <td>{r.percent.toFixed(1)}</td>
                      <td>{dist(r.distance)}</td>
                      <td>{dist(r.empty)}</td>
                      <td>{r.turns}</td>
                      <td>{r.duration.toFixed(0)}</td>
                      <td>{area(r.overlap)}</td>
                      <td>{r.reposition}</td>
                      <td>{dist(r.station)}</td>
                      <td>{r.score.toFixed(3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {Object.entries(selected.costs).map(([k, v]) => (
              <span key={k}>
                {k} {v.toFixed(2)} × {o.weights[k]} ·{" "}
              </span>
            ))}
          </details>
          <button disabled={busy} onClick={() => animate(preview < 0 ? 0 : -1)}>
            {preview < 0 ? "Preview animation" : "End preview"}
          </button>
          <div className="numbers">
            <b>
              Pass {m.lap}/{selected.passes} · {m.passes} done
            </b>
            <span>
              Segment {Math.min(m.index + 1, plan.segments.length)}/
              {plan.segments.length}
            </span>
            <span>Work {area(plan.area)}</span>
            <span>Reachable ≤ {area(plan.reachable)}</span>
            <span>Covered {area(m.covered)}</span>
            <span>Left {area(plan.area - m.covered)}</span>
            <span>Travel {dist(m.distance)}</span>
            <span>Working {dist(m.productive)}</span>
            <span>Empty {dist(m.distance - m.productive)}</span>
            <span>Turns {m.turns}</span>
            <span>Elapsed {m.elapsed.toFixed(1)} s</span>
            <span>
              ETA ≈ {Math.max(0, selected.duration - m.elapsed).toFixed(0)} s
            </span>
            <span>Overlap {area(m.overlap)}</span>
            <span>Skipped {m.skipped}</span>
            <span>
              Bucket {m.bucket.toFixed(2)}/{m.capacity.toFixed(1)} L
            </span>
            <span>
              Swaps {m.replacements} · {m.total.toFixed(1)} L
            </span>
          </div>
        </>
      )}
      <fieldset id="execution" disabled={!s.driver}>
        {intent &&
          intent.token === m.token &&
          intent.phase === phase &&
          !changed && (
            <div role="alert">
              <p>{intent.question}</p>
              <button
                className="primary"
                onClick={() => {
                  send(intent.op, { token: intent.token, confirmed: true });
                  ask(null);
                }}
              >
                Confirm motion
              </button>
              <button onClick={() => ask(null)}>Go back</button>
            </div>
          )}
        {phase === "Ready" && !changed && !s.armed && !s.paused && (
          <button
            className="primary"
            onClick={() => {
              animate(-1);
              action(
                "execute",
                `Start simulated coverage with route #${(plan?.selected ?? 0) + 1} · ${selected?.strategy}?`,
              );
            }}
          >
            Start simulation
          </button>
        )}
        {phase === "Running" && (
          <>
            <button onClick={() => action("mission_pause")}>
              Pause mission
            </button>
            <button
              onClick={() =>
                send("event", { id: crypto.randomUUID(), label: "Bucket full" })
              }
            >
              Bucket full
            </button>
          </>
        )}
        {phase === "Paused" && (
          <>
            <button
              className="primary"
              onClick={() =>
                action("mission_resume", "Resume simulated motion?")
              }
            >
              Resume mission
            </button>
            <button
              disabled={
                m.skipping ||
                !plan?.segments[m.index]?.[2] ||
                m.stage !== "work"
              }
              onClick={() => action("skip")}
            >
              Skip work · travel dry
            </button>
          </>
        )}
        {phase === "Waiting for bucket" && (
          <div role="alert">
            <strong>Bucket full · stopped</strong>
            <p>
              Checkpoint {m.checkpoint?.pose.slice(0, 2).map(dist).join(", ")}
              {m.checkpoint &&
                ` · Pass ${m.checkpoint.lap}, segment ${m.checkpoint.segment + 1} · ${new Date(m.checkpoint.at * 1000).toLocaleTimeString()}`}
            </p>
            {m.stage === "dispatch" ? (
              <button
                onClick={() =>
                  action("dispatch", "Travel to station in simulation?")
                }
              >
                Send to station
              </button>
            ) : (
              <button onClick={() => action("replace")}>
                Confirm bucket emptied
              </button>
            )}
          </div>
        )}
        {busy && (
          <button onClick={() => action("cancel_mission")}>
            Cancel mission
          </button>
        )}
      </fieldset>
      {advice && (
        <p>
          Review “{advice.label}” on the map.{" "}
          {advice.label === "Missed area"
            ? "Consider cleanup."
            : "Check clearance and consider an exclusion."}{" "}
          No automatic edits.
        </p>
      )}
      <details>
        <summary>Mission library</summary>
        <label>
          Name
          <input
            value={name}
            maxLength={40}
            onChange={(e) => rename(e.target.value)}
          />
        </label>
        <button
          disabled={locked || pendingScene}
          onClick={() => {
            if (
              !s.missionNames?.includes(name) ||
              confirm("Replace saved definition?")
            )
              send("save_mission", { name, options: o });
          }}
        >
          Save mission
        </button>
        {s.missionNames?.map((n) => (
          <button
            key={n}
            disabled={locked}
            onClick={() => {
              if (confirm("Reset simulation to this saved draft?")) {
                edit(null);
                send("load_mission", { name: n, confirmed: true });
              }
            }}
          >
            Load {n}
          </button>
        ))}
        <button
          onClick={() => {
            const link = document.createElement("a");
            const scene = {
              ...s.scene,
              robot: { ...s.scene.robot, measured: {} },
            };
            link.href = URL.createObjectURL(
              new Blob([JSON.stringify({ version: 1, scene, options: o })], {
                type: "application/json",
              }),
            );
            link.download = "mission.json";
            link.click();
            setTimeout(() => URL.revokeObjectURL(link.href), 1000);
          }}
        >
          Export mission
        </button>
        <label>
          Import draft
          <input
            disabled={locked}
            type="file"
            accept=".json"
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              try {
                if (f.size > 30000) throw Error();
                const definition = JSON.parse(await f.text());
                if (
                  confirm("Validate and reset to imported simulation draft?")
                ) {
                  edit(null);
                  send("import_mission", { confirmed: true, definition });
                }
              } catch {
                alert("Invalid or oversized mission");
              }
            }}
          />
        </label>
      </details>
    </details>
  );
}
