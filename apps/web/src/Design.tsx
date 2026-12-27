import { useState } from "react";
import { Num } from "./Fields";
import type { State, Options, Send } from "./types";
const columns: Record<string, string> = {
  name: "Design",
  total: "Work %",
  area: "Work m²",
  reachable: "Reach %",
  reachArea: "Reach m²",
  inaccessible: "Outside reach m²",
  distance: "Travel m",
  turns: "Turns",
  empty: "Empty m",
  working: "Working m",
  seconds: "Motion s",
  trips: "Loads",
  turnSpace: "Pivot Ø m",
  passage: "Gap m",
  remaining: "Left m³",
  error: "Issues",
};
export default function Design({
  s,
  send,
  o,
}: {
  s: State;
  send: Send;
  o: Options;
}) {
  const [designs, change] = useState([
    { name: "Compact", length: 0.5, width: 0.4, conveyor: 0.35 },
    { name: "Standard", length: 0.6, width: 0.5, conveyor: 0.45 },
    { name: "Wide", length: 0.7, width: 0.6, conveyor: 0.55 },
  ]);
  const [request, set] = useState({ id: "", input: "" });
  const [order, sort] = useState({ key: "total", dir: -1 });
  const input = JSON.stringify([designs, o, s.scene]);
  const result =
    s.analysis?.id === request.id && request.input === input
      ? s.analysis
      : null;
  const rows = [...(result?.rows || [])].sort((a, b) => {
    const x = a[order.key],
      y = b[order.key];
    return (
      order.dir *
      (typeof x === "number" && typeof y === "number"
        ? x - y
        : String(x ?? "").localeCompare(String(y ?? "")))
    );
  });
  const keys = Object.keys(columns);
  function csv() {
    const data = [
      Object.values(columns),
      ...rows.map((r) => keys.map((k) => r[k] ?? "")),
    ]
      .map((r) =>
        r
          .map(
            (v) =>
              `"${String(v)
                .replaceAll('"', '""')
                .replace(/^([=+\-@])/, "'$1")}"`,
          )
          .join(","),
      )
      .join("\r\n");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([data], { type: "text/csv" }));
    a.download = "synthetic-designs.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return (
    <details>
      <summary>Design Comparison</summary>
      <p>
        Same saved scenario, seed {s.scene.seed}, terrain and tool offset.
        Editable dimensions in metres. Each design uses its nearest legal start.
      </p>
      {designs.map((d, i) => (
        <details key={i}>
          <summary>
            {d.name} · {d.length} × {d.width} m
          </summary>
          <label>
            Design name
            <input
              value={d.name}
              maxLength={40}
              onChange={(e) =>
                change(
                  designs.map((x, j) =>
                    i === j ? { ...x, name: e.target.value } : x,
                  ),
                )
              }
            />
          </label>
          {(["length", "width", "conveyor"] as const).map((k) => (
            <Num
              key={k}
              title={k + " (m)"}
              value={d[k]}
              set={(v) =>
                change(designs.map((x, j) => (i === j ? { ...x, [k]: v } : x)))
              }
            />
          ))}
        </details>
      ))}
      <button
        disabled={designs.length >= 5}
        onClick={() =>
          change([
            ...designs,
            { ...designs[1], name: `Custom ${designs.length + 1}` },
          ])
        }
      >
        Add custom design
      </button>
      <button
        onClick={() => {
          const id = crypto.randomUUID();
          set({ id, input });
          send("analyze", { id, draft: s.scene, options: o, designs });
        }}
      >
        Compare designs
      </button>
      {result?.error && <p role="alert">{result.error}</p>}
      {!!rows.length && (
        <>
          <p>
            Sort by column. Compare fewer turns against missed soil. Gap
            estimates use obstacle pairs and walls; loads include the final
            partial bucket. Motion excludes hauling.
          </p>
          <div className="comparison">
            <table>
              <thead>
                <tr>
                  {keys.map((k) => (
                    <th key={k}>
                      <button
                        onClick={() =>
                          sort({
                            key: k,
                            dir: order.key === k ? -order.dir : 1,
                          })
                        }
                      >
                        {columns[k]}
                        {order.key === k ? (order.dir === 1 ? " ↑" : " ↓") : ""}
                      </button>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r, i) => (
                  <tr key={i}>
                    {keys.map((k) => (
                      <td key={k}>
                        {typeof r[k] === "number"
                          ? Number(r[k].toFixed(3))
                          : r[k]}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <button onClick={csv}>Export CSV</button>
        </>
      )}
    </details>
  );
}
