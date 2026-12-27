import { useState } from "react";
import type { State, Send, Scene, Shape, Pose, Options, XY } from "./types";
import Coverage, { Overlay } from "./Coverage";
import Placement from "./Placement";
import { degrees, radians, display, units } from "./units";
import { Num, useUnits, Units } from "./Fields";
import Controls from "./Controls";
import MapView from "./MapView";
import { Maps, Teach } from "./Records";

const steps = [
  [
    "Project",
    "Load a saved scenario or duplicate it under a new name. Save a mission to keep the project with its route settings.",
    "#room",
  ],
  [
    "Room & start",
    "Set dimensions and units, then choose a corner. If the robot does not fit, request automatic placement and check the proposed shift.",
    "#room",
  ],
  [
    "Robot",
    "Save your room edits first. Open Settings in the top menu to choose a profile and verify the tool width.",
    "#robot-summary",
  ],
  [
    "Obstacles",
    "Add solid objects or exclusions. Tap an object on the map to edit it. Save changes before planning.",
    "#objects",
  ],
  [
    "Work area",
    "Use the room or draw a boundary. Keep structural exclusions clear. Set excavation depth in synthetic terrain.",
    "#zone",
  ],
  [
    "Route",
    "Choose a strategy and pass count, then compare routes. Generation never starts motion.",
    "#generate",
  ],
  [
    "Compare",
    "Review travel and uncovered area. White marks the current segment; mint arrows show work direction. Dashed links are dry travel.",
    "#compare",
  ],
  [
    "Run",
    "Preview the chosen route. Starting or resuming needs a separate confirmation. STOP interrupts from any screen.",
    "#execution",
  ],
  [
    "Results",
    "Check remaining depth, missed area and material estimates. Save a mission definition for a fresh run.",
    "#results",
  ],
];
function reveal(selector: string) {
  const el = document.querySelector<HTMLElement>(selector);
  if (!el) return;
  for (let node: HTMLElement | null = el; node; node = node.parentElement)
    if (node instanceof HTMLDetailsElement) node.open = true;
  el.scrollIntoView({ block: "start" });
  if (!el.matches("button,summary,select,input")) el.tabIndex = -1;
  el.focus({ preventScroll: true });
}
function Guide({ s, send, locked }: { s: State; send: Send; locked: boolean }) {
  const [index, step] = useState(0);
  const [title, help, target] = steps[index];
  function example() {
    let name = "Crawlspace",
      n = 2;
    while (s.scenes.includes(name)) name = `Crawlspace ${n++}`;
    send("configure", {
      scene: {
        ...s.defaults,
        name,
        width: 5,
        height: 6.6,
        shapes: [],
        start: [0.5, 0.5, 0],
      },
    });
  }
  return (
    <details className="guide">
      <summary>Guided setup · project to results</summary>
      <p>
        {s.driver
          ? "Disarm and save edits before creating a new example."
          : "Take control below to create a project."}{" "}
        Example: 355 ft² · 4 in synthetic goal. Creates a new scenario and
        resets this simulation.
      </p>
      <button
        disabled={locked || s.phase !== "Draft" || s.distance > 0}
        onClick={example}
      >
        Create crawlspace example
      </button>
      <label>
        Step
        <select
          aria-label="Setup step"
          value={index}
          onChange={(e) => step(+e.target.value)}
        >
          {steps.map(([name], i) => (
            <option key={name} value={i}>
              {i + 1}. {name}
            </option>
          ))}
        </select>
      </label>
      <p>{help}</p>
      {index === 2 && (
        <p id="robot-summary">
          {s.scene.robot.name} · {s.scene.robot.length} × {s.scene.robot.width}{" "}
          m
        </p>
      )}
      {index >= 6 && !s.plan && (
        <p>Generate a route first to unlock comparison and results.</p>
      )}
      <div className="wrap">
        <button disabled={!index} onClick={() => step(index - 1)}>
          Back
        </button>
        <button
          onClick={() =>
            reveal(
              index >= 6 && !s.plan
                ? "#generate"
                : document.querySelector(target)
                  ? target
                  : ".coverage",
            )
          }
        >
          {index >= 6 && !s.plan ? "Show route" : `Show ${title.toLowerCase()}`}
        </button>
        <button
          disabled={index === steps.length - 1}
          onClick={() => step(index + 1)}
        >
          Next
        </button>
      </div>
    </details>
  );
}

export default function Studio({ s, send }: { s: State; send: Send }) {
  return <Workspace key={s.run + JSON.stringify(s.scene)} s={s} send={send} />;
}
function Workspace({ s, send }: { s: State; send: Send }) {
  const [unit, setUnit] = useUnits();
  const [scene, update] = useState(s.scene),
    [undo, history] = useState<Scene[]>([]),
    [placing, place] = useState(false);
  const [preset, choose] = useState("Custom");
  const [redo, future] = useState<Scene[]>([]);
  const locked =
    !s.driver ||
    s.armed ||
    !!s.moving ||
    ["Planning", "Paused", "Waiting for bucket"].includes(s.phase);
  const [draft, setDraft] = useState<Options | null>(null),
    [draw, setDraw] = useState(""),
    [vertices, setVertices] = useState<XY[]>([]);
  const [preview, setPreview] = useState(-1),
    [overlay, show] = useState(true);
  const options = draft ?? s.options;
  const [layer, layerSet] = useState("Coverage");
  function plot(x: number, y: number) {
    const p: XY = [+x.toFixed(4), +y.toFixed(4)];
    if (draw === "Station" && options) {
      setDraft({ ...options, station: p });
      setDraw("");
    } else setVertices([...vertices, p]);
  }
  function edit(p: Partial<Scene>) {
    future([]);
    history([...undo.slice(-29), scene]);
    update({ ...scene, ...p });
  }
  function start(p: Pose) {
    choose("Custom");
    edit({ start: p });
  }
  function corner(name: string) {
    choose(name);
    if (name === "Custom") return;
    const a = scene.start[2],
      c = Math.abs(Math.cos(a)),
      b = Math.abs(Math.sin(a)),
      r = scene.robot;
    const x = Math.max(0.4, scene.margin + (r.length * c + r.width * b) / 2),
      y = Math.max(0.4, scene.margin + (r.width * c + r.length * b) / 2);
    edit({
      start:
        name === "Center"
          ? [scene.width / 2, scene.height / 2, a]
          : [
              name.endsWith("right") ? scene.width - x : x,
              name.startsWith("Top") ? scene.height - y : y,
              a,
            ],
    });
  }
  function shape(i: number, p: Partial<Shape>) {
    edit({
      shapes: scene.shapes.map((o, j) => (i === j ? { ...o, ...p } : o)),
    });
  }
  function save(next: Scene) {
    if (next.name !== s.scene.name && s.scenes.includes(next.name)) {
      alert("Choose an unused scenario name");
      return;
    }
    send("configure", { scene: next });
    place(false);
  }
  const factor = units[unit],
    area = s.area / factor ** 2;
  return (
    <main className="studio">
      <section className="world">
        <h2>
          {scene.name} {undo.length > 0 && "· Draft"}{" "}
          <small>
            {display(scene.width, unit)} × {display(scene.height, unit)} {unit}
          </small>
        </h2>
        <MapView
          s={s}
          scene={scene}
          selectObject={(i) => reveal(`#object-${i}`)}
          place={
            draw && !locked
              ? plot
              : placing && !locked
                ? (x, y) => {
                    start([+x.toFixed(4), +y.toFixed(4), scene.start[2]]);
                    place(false);
                  }
                : undefined
          }
        >
          {options && overlay && (
            <Overlay
              s={s}
              o={options}
              vertices={vertices}
              preview={preview}
              layer={layer}
              dirty={!!draft || !!undo.length}
            />
          )}
        </MapView>
        {draw && (
          <strong>
            Tap map · {draw} · {vertices.length} vertices
          </strong>
        )}
        {s.plan && (
          <div className="legend">
            <label>
              Terrain layer
              <select value={layer} onChange={(e) => layerSet(e.target.value)}>
                {[
                  "Coverage",
                  "Remaining depth",
                  "Excavated depth",
                  "Untouched",
                  "Finished",
                  "Overlap",
                  "Unreachable",
                  "Exclusions",
                ].map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            </label>
            {layer.includes("depth") && (
              <small>
                Light to dark · 0–
                {((s.mission?.terrain?.scale ?? 0) * 100).toFixed(1)} cm
              </small>
            )}
            <button onClick={() => show(!overlay)}>
              {overlay ? "Hide" : "Show"} coverage
            </button>
            {layer === "Coverage" && (
              <>
                <span>Untouched</span>
                <span>Once</span>
                <span>Repeat</span>
                <span>Missed</span>
                <span>Restricted</span>
                <span>Unreachable</span>
              </>
            )}
          </div>
        )}
        <div className="stats">
          <span>
            Estimate · {display(s.pose[0], unit)}, {display(s.pose[1], unit)}{" "}
            {unit} · {degrees(s.pose[2]).toFixed(1)}°
          </span>
          <span>
            Travel · {display(s.distance, unit)} {unit}
          </span>
          <span>Motion · {s.elapsed.toFixed(2)} s</span>
          <span>Rotation · {degrees(s.rotation).toFixed(1)}°</span>
          {!s.plan && (
            <span>
              Sim. coverage ≈ {area.toFixed(2)} {unit}² ·{" "}
              {((100 * s.area) / s.scene.width / s.scene.height).toFixed(1)}%
            </span>
          )}
        </div>
        <p>
          Mint estimate · Blue truth · Gold start · White home. Dashed beams: no
          echo. Coverage layer shows recent swath.
        </p>
      </section>
      <aside>
        <Guide
          s={s}
          send={send}
          locked={locked || !!draft || !!draw || !!undo.length}
        />
        {options && s.mission && (
          <Coverage
            s={s}
            send={send}
            unit={unit}
            o={options}
            edit={setDraft}
            dirty={!!draft}
            pendingScene={!!undo.length}
            draw={draw}
            setDraw={setDraw}
            vertices={vertices}
            setVertices={setVertices}
            preview={preview}
            animate={setPreview}
          />
        )}
        <Controls s={s} send={send} />
        <details open>
          <summary>Simulator · {s.scale}×</summary>
          <div className="wrap">
            <button
              disabled={!s.driver}
              onClick={() => send(s.paused ? "resume" : "pause")}
            >
              {s.paused ? "Resume simulation" : "Pause"}
            </button>
            <select
              aria-label="Simulation speed"
              disabled={locked}
              value={s.scale}
              onChange={(e) => send("speed", { scale: +e.target.value })}
            >
              {[0.25, 0.5, 1, 2, 5].map((n) => (
                <option key={n} value={n}>
                  {n}×
                </option>
              ))}
            </select>
            <select
              aria-label="Fault"
              disabled={!s.driver || !!s.moving}
              value={s.fault}
              onChange={(e) => send("fault", { fault: e.target.value })}
            >
              {["normal", "slip", "blocked"].map((v) => (
                <option key={v}>{v}</option>
              ))}
            </select>
          </div>
          <button disabled={locked} onClick={() => send("reset")}>
            Reset to start
          </button>
          <button disabled={locked} onClick={() => send("trail")}>
            Clear trail
          </button>
          <button disabled={locked} onClick={() => send("restart")}>
            Restart simulation
          </button>
          <button
            disabled={!s.driver || !!s.moving}
            onClick={() => send("mark")}
          >
            + Marker
          </button>
          <button
            disabled={!s.driver || !!s.moving}
            onClick={() => send("mark", { kind: "home" })}
          >
            Set current as home
          </button>
          <p>
            Disarm to reset or edit. Arrows / WASD move · Space stops · Esc
            cancels.
          </p>
        </details>
        <details id="room">
          <summary>Scenario & start</summary>
          <Units unit={unit} set={setUnit} />
          <fieldset disabled={locked}>
            <label>
              Load scenario
              <select
                value=""
                onChange={(e) => {
                  if (
                    e.target.value &&
                    confirm(
                      "Reload saved scenario and reset simulation? Unsaved edits will be lost.",
                    )
                  ) {
                    history([]);
                    future([]);
                    update(s.scene);
                    send("select", { name: e.target.value });
                  }
                }}
              >
                <option value="">Choose…</option>
                {s.scenes.map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
            </label>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                save(scene);
              }}
            >
              <label>
                Scenario name
                <input
                  required
                  maxLength={40}
                  value={scene.name}
                  onChange={(e) => edit({ name: e.target.value })}
                />
              </label>
              {(["width", "height", "margin", "grid"] as const).map((k) => (
                <Num
                  key={k}
                  title={
                    {
                      width: "Room width",
                      height: "Room length",
                      margin: "Wall margin",
                      grid: "Grid",
                    }[k]
                  }
                  value={scene[k]}
                  unit={unit}
                  min={k === "margin" ? 0 : 0.001}
                  set={(n) => edit({ [k]: n })}
                />
              ))}
              <Num
                title="Random seed"
                value={scene.seed}
                min={0}
                step="1"
                set={(seed) => edit({ seed })}
              />
              <label>
                Starting position
                <select
                  aria-label="Starting position"
                  value={preset}
                  onChange={(e) => corner(e.target.value)}
                >
                  {[
                    "Bottom left",
                    "Bottom right",
                    "Top left",
                    "Top right",
                    "Center",
                    "Custom",
                  ].map((n) => (
                    <option key={n}>{n}</option>
                  ))}
                </select>
              </label>
              <Num
                title="Start X"
                unit={unit}
                value={scene.start[0]}
                set={(x) => start([x, scene.start[1], scene.start[2]])}
              />
              <Num
                title="Start Y"
                unit={unit}
                value={scene.start[1]}
                set={(y) => start([scene.start[0], y, scene.start[2]])}
              />
              <Num
                title="Heading °"
                min={0}
                max={359}
                step="1"
                value={degrees(scene.start[2])}
                set={(a) => start([scene.start[0], scene.start[1], radians(a)])}
              />
              <button
                type="button"
                aria-pressed={placing}
                onClick={() => place(!placing)}
              >
                {placing ? "Cancel placement" : "Pick start on map"}
              </button>
              <button className="primary">Save as starting position</button>
              {options && (
                <Placement s={s} send={send} scene={scene} options={options} />
              )}
            </form>
            <button
              onClick={() => {
                const name = prompt("New scenario name");
                if (name && name !== scene.name) save({ ...scene, name });
              }}
            >
              Duplicate
            </button>
            <button
              onClick={() => {
                if (
                  confirm(
                    "Replace this scenario with demo defaults and restart? Saved maps remain.",
                  )
                )
                  save({ ...s.defaults, name: s.scene.name });
              }}
            >
              Reset scenario
            </button>
          </fieldset>
        </details>
        <details id="objects">
          <summary>
            Map editor · {scene.shapes.length}{" "}
            {scene.shapes.length === 1 ? "object" : "objects"}
          </summary>
          <fieldset disabled={locked}>
            {(["rectangle", "circle"] as const).map((kind) => (
              <button
                key={kind}
                onClick={() =>
                  edit({
                    shapes: [
                      ...scene.shapes,
                      {
                        kind,
                        x: scene.width / 2,
                        y: scene.height / 2,
                        width: 0.5,
                        height: 0.5,
                        exclusion: false,
                      },
                    ],
                  })
                }
              >
                Add {kind}
              </button>
            ))}
            {scene.shapes.map((o, i) => (
              <details key={i} id={`object-${i}`}>
                <summary>
                  {i + 1} · {o.kind} {o.exclusion ? "exclusion" : "obstacle"}
                </summary>
                {(["x", "y", "width", "height"] as const).map((k) =>
                  o.kind === "circle" && k === "height" ? null : (
                    <Num
                      title={
                        k === "width" && o.kind === "circle" ? "Diameter" : k
                      }
                      key={k}
                      unit={unit}
                      value={o[k]}
                      min={0.001}
                      set={(n) => shape(i, { [k]: n })}
                    />
                  ),
                )}
                <label>
                  Exclusion zone
                  <input
                    type="checkbox"
                    checked={o.exclusion}
                    onChange={(e) => shape(i, { exclusion: e.target.checked })}
                  />
                </label>
                <button
                  onClick={() =>
                    edit({ shapes: scene.shapes.filter((_, j) => j !== i) })
                  }
                >
                  Delete object
                </button>
              </details>
            ))}
            <button className="primary" onClick={() => save(scene)}>
              Save scenario & restart
            </button>
          </fieldset>
        </details>
        {undo.length > 0 && (
          <button
            disabled={locked}
            onClick={() => {
              future([...redo, scene]);
              update(undo.at(-1)!);
              history(undo.slice(0, -1));
              choose("Custom");
            }}
          >
            Undo edit
          </button>
        )}
        {!!redo.length && (
          <button
            disabled={locked}
            onClick={() => {
              history([...undo, scene]);
              update(redo.at(-1)!);
              future(redo.slice(0, -1));
              choose("Custom");
            }}
          >
            Redo edit
          </button>
        )}
        <Maps s={s} send={send} />
        <details>
          <summary>Teach history</summary>
          <Teach
            s={s}
            send={send}
            review={() => {
              if (options) {
                setDraft({ ...options, recovery: true });
                reveal(".coverage");
              }
            }}
          />
        </details>
        <details>
          <summary>Simulation diagnostics</summary>
          <p>
            {s.scene.robot.name} · {s.version}
          </p>
          <p>
            Truth (m, rad) {s.truth.map((n) => n.toFixed(3)).join(", ")} ·
            sampled {new Date(s.sampled * 1000).toLocaleTimeString()}
          </p>
          <p>
            Use Settings for robot profiles or Diagnostics for a sensor check.
          </p>
        </details>
      </aside>
    </main>
  );
}
