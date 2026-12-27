import { useRef, useState } from "react";
import { degrees } from "./units";
import type { State, Pose, Scene } from "./types";

const layers = [
  "Footprint",
  "Estimated path",
  "Ground truth",
  "Start",
  "Home",
  "Rays",
  "Obstacles",
  "Exclusions",
  "Grid",
  "Coverage",
  "Teach",
];
const points = (path: Pose[]) => path.map(([x, y]) => `${x},${y}`).join(" ");
const transform = ([x, y, a]: Pose) =>
  `translate(${x} ${y}) rotate(${degrees(a)})`;
export default function MapView({
  s,
  scene = s.scene,
  mini = false,
  children,
  place,
  selectObject,
}: {
  s: State;
  scene?: Scene;
  mini?: boolean;
  children?: React.ReactNode;
  place?: (x: number, y: number) => void;
  selectObject?: (i: number) => void;
}) {
  const [hidden, setHidden] = useState(["Coverage"]);
  const show = (layer: string) => !hidden.includes(layer);
  const [zoom, setZoom] = useState(1),
    [pan, setPan] = useState([0, 0]);
  const drag = useRef<number[] | null>(null);
  const { width: w, height: h, robot: r } = scene;
  const k = Math.max(w, h) / 7,
    grid = Math.max(0.05, scene.grid);
  const vw = (w + 0.6 * k) / zoom,
    vh = (h + 0.6 * k) / zoom;
  const arrow = (
    <path
      d="M.46 0L-.32 .32L-.15 0L-.32 -.32Z"
      transform={`scale(${r.length} ${r.width})`}
    />
  );
  const body = (
    <rect
      width={r.length}
      height={r.width}
      x={-r.length / 2}
      y={-r.width / 2}
      rx=".025"
    />
  );
  const worldPoint = (svg: SVGSVGElement, x: number, y: number) =>
    new DOMPoint(x, y).matrixTransform(svg.getScreenCTM()!.inverse());
  const strokes: Pose[][] = [[]];
  for (const m of s.doc.marks) {
    const current = strokes.at(-1)!;
    if (m.kind === "close" && current.length) {
      current.push(current[0]);
      strokes.push([]);
    }
    if (["boundary", "exclusion"].includes(m.kind)) current.push(m.pose);
  }
  return (
    <div className={mini ? "mini" : "canvas"}>
      {!mini && (
        <div className="tools">
          <button
            aria-label="Zoom in"
            disabled={zoom >= 10}
            onClick={() => setZoom(Math.min(10, zoom * 1.35))}
          >
            +
          </button>
          <button
            aria-label="Zoom out"
            disabled={zoom <= 0.5}
            onClick={() => setZoom(Math.max(0.5, zoom / 1.35))}
          >
            −
          </button>
          <button
            title="Fit the whole room and reset pan"
            onClick={() => {
              setZoom(1);
              setPan([0, 0]);
            }}
          >
            Fit
          </button>
          <details>
            <summary>Layers</summary>
            <div>
              {layers.map((l) => (
                <label key={l}>
                  {l}
                  <input
                    type="checkbox"
                    checked={show(l)}
                    onChange={() =>
                      setHidden(
                        show(l)
                          ? [...hidden, l]
                          : hidden.filter((n) => n !== l),
                      )
                    }
                  />
                </label>
              ))}
            </div>
          </details>
          <span>{place ? "Tap to set centre" : "Drag to pan"}</span>
        </div>
      )}
      <svg
        aria-label="Scenario map"
        viewBox={`${(w - vw) / 2 + pan[0]} ${-(h + vh) / 2 + pan[1]} ${vw} ${vh}`}
        onPointerDown={(e) => {
          if (mini) return;
          const svg = e.currentTarget,
            p = worldPoint(svg, e.clientX, e.clientY);
          if (place) {
            place(p.x, -p.y);
            return;
          }
          svg.setPointerCapture(e.pointerId);
          drag.current = [e.clientX, e.clientY, ...pan];
        }}
        onPointerMove={(e) => {
          if (!drag.current) return;
          const [x, y, a, b] = drag.current,
            scale = e.currentTarget.getScreenCTM()!.a;
          setPan([a + (x - e.clientX) / scale, b + (y - e.clientY) / scale]);
        }}
        onPointerUp={(e) => {
          const origin = drag.current;
          drag.current = null;
          if (
            !origin ||
            place ||
            mini ||
            Math.hypot(origin[0] - e.clientX, origin[1] - e.clientY) > 6
          )
            return;
          const { x, y } = worldPoint(e.currentTarget, e.clientX, e.clientY);
          const i = scene.shapes
            .map(
              (o) =>
                show(o.exclusion ? "Exclusions" : "Obstacles") &&
                (o.kind === "circle"
                  ? Math.hypot(o.x - x, o.y + y) <= o.width / 2
                  : Math.abs(o.x - x) <= o.width / 2 &&
                    Math.abs(o.y + y) <= o.height / 2),
            )
            .lastIndexOf(true);
          if (i >= 0) selectObject?.(i);
        }}
        onLostPointerCapture={() => (drag.current = null)}
        onPointerCancel={() => (drag.current = null)}
      >
        <defs>
          <pattern
            id="grid"
            width={grid}
            height={grid}
            patternUnits="userSpaceOnUse"
          >
            <path
              d={`M0 ${grid}V0H${grid}`}
              fill="none"
              stroke="#354956"
              strokeWidth={0.012 * k}
            />
          </pattern>
        </defs>
        <g transform="scale(1,-1)">
          <rect
            width={w}
            height={h}
            fill={show("Grid") ? "url(#grid)" : "#101d26"}
            stroke="#92acbc"
            strokeWidth={0.022 * k}
          />
          {scene.shapes.map((o, i) => {
            if (!show(o.exclusion ? "Exclusions" : "Obstacles")) return null;
            return (
              <g
                key={i}
                fill={o.exclusion ? "#9e463b77" : "#607784"}
                stroke={o.exclusion ? "#ff8877" : "#adc2ce"}
                strokeWidth={0.014 * k}
                strokeDasharray={o.exclusion ? ".07 .04" : undefined}
              >
                {o.kind === "circle" ? (
                  <circle cx={o.x} cy={o.y} r={o.width / 2} />
                ) : (
                  <rect
                    x={o.x - o.width / 2}
                    y={o.y - o.height / 2}
                    width={o.width}
                    height={o.height}
                  />
                )}
              </g>
            );
          })}
          {children}
          {!mini &&
            show("Teach") &&
            s.events
              .filter(
                (e) =>
                  e.pose &&
                  e.scenario === scene.name &&
                  !["Correction", "Undo"].includes(e.label) &&
                  !s.events.some(
                    (x) => x.label === "Undo" && x.target === e.id,
                  ),
              )
              .map((e) => (
                <g
                  key={e.id}
                  transform={`translate(${e.pose![0]},${e.pose![1]}) scale(1,-1)`}
                >
                  <title>
                    {e.label} · {e.note}
                  </title>
                  <circle
                    r={0.105 * k}
                    fill="#ffce70"
                    stroke="#121920"
                    strokeWidth={0.02 * k}
                  />
                  <text
                    fontSize={0.14 * k}
                    textAnchor="middle"
                    dy=".35em"
                    fill="#121920"
                  >
                    {s.events.length - s.events.indexOf(e)}
                  </text>
                </g>
              ))}
          {show("Coverage") && !s.plan && (
            <polyline
              points={points(s.actualTrail)}
              stroke="#65dca74d"
              strokeWidth={r.conveyor ?? r.width}
              fill="none"
            />
          )}
          {strokes.map((path, i) => (
            <polyline
              key={i}
              points={points(path)}
              fill="none"
              stroke="#ffbf67"
              strokeWidth={0.025 * k}
            />
          ))}
          {s.doc.marks.map((m, i) =>
            m.kind === "home"
              ? show("Home") && (
                  <g key={i} transform={transform(m.pose)} fill="#fff">
                    <circle r=".1" />
                    <path d="M0 0H.32" stroke="white" strokeWidth=".025" />
                  </g>
                )
              : m.kind !== "close" && (
                  <circle
                    key={i}
                    cx={m.pose[0]}
                    cy={m.pose[1]}
                    r={0.05 * k}
                    fill="#ffbf67"
                  />
                ),
          )}
          {show("Estimated path") && (
            <polyline
              points={points(s.trail)}
              fill="none"
              stroke="#54e7c3"
              strokeWidth={0.026 * k}
            />
          )}
          {show("Start") && (
            <g
              transform={transform(scene.start)}
              fill="#ffd275"
              stroke="#ffd275"
              strokeWidth=".016"
            >
              <g fill="none" strokeDasharray=".05 .03">
                {body}
              </g>
              {arrow}
            </g>
          )}
          {show("Ground truth") && (
            <g
              transform={transform(s.truth)}
              fill="#6db3ff33"
              stroke="#6db3ff"
              strokeWidth=".02"
            >
              {body}
              {show("Rays") &&
                r.sensors.map((t, i) => (
                  <path
                    key={i}
                    transform={`translate(${t.x} ${t.y}) rotate(${degrees(t.angle)})`}
                    d={`M0 0H${s.ranges[i] == null ? r.range_m : s.ranges[i]! / 100}`}
                    strokeDasharray={
                      s.ranges[i] == null ? ".06 .06" : undefined
                    }
                    strokeWidth=".012"
                  />
                ))}
            </g>
          )}
          <g transform={transform(s.pose)} fill="#54e7c3">
            {show("Footprint") && (
              <g fill="#15483e99" stroke="#54e7c3" strokeWidth=".014">
                {body}
                {[-1, 1].map((i) => (
                  <g key={i}>
                    <rect
                      x={r.axle - r.diameter / 2}
                      y={(i * r.track) / 2 - 0.018}
                      width={r.diameter}
                      height=".036"
                    />
                    <circle
                      cx={r.length * 0.36}
                      cy={i * r.width * 0.3}
                      r=".02"
                    />
                  </g>
                ))}
              </g>
            )}
            {arrow}
          </g>
        </g>
      </svg>
    </div>
  );
}
