import { useRef } from "react";
import type { State, Send } from "./types";
const labels = [
  "Bucket full",
  "Emptied",
  "At reference",
  "Stuck",
  "Pass complete",
  "Soft dirt",
  "Hard soil",
  "Excessive wheel slip",
  "Obstacle encountered",
  "Wall reached",
  "Area completed",
  "Missed area",
  "Collection station",
  "Reference correction",
];
export function Maps({ s, send }: { s: State; send: Send }) {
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
              width: s.scene.width,
              height: s.scene.height,
            });
          }}
        >
          <label>
            Name
            <input required name="name" defaultValue={d.name} />
          </label>
          {(d.width !== s.scene.width || d.height !== s.scene.height) && (
            <p>
              Loaded annotations: {d.width} × {d.height} m. Saving creates a
              revision with the current scenario dimensions.
            </p>
          )}
          <button>Save rectangle & marks</button>
        </form>
        {s.names.map((name) => (
          <button key={name} onClick={() => send("load", { name })}>
            Load {name}
          </button>
        ))}
        <p>
          Legacy annotations only. Edit room dimensions and solid objects in
          Scenario. Loading marks never changes the starting pose.
        </p>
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
export function Teach({ s, send }: { s: State; send: Send }) {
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
            {e.pass_number && ` · pass ${e.pass_number}`}
            {e.clearance != null && `${e.clearance} m`}
            {s.driver && (
              <button
                onClick={() => {
                  const note = prompt(
                    `Correction for ${e.label}`,
                    e.note || "",
                  );
                  if (note) record("Correction", { target: e.id, note });
                }}
              >
                Correct
              </button>
            )}
          </p>
        ))}
      </details>
    </section>
  );
}
