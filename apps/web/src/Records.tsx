import { useRef, useState } from "react";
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
export function Teach({
  s,
  send,
  review,
}: {
  s: State;
  send: Send;
  review: () => void;
}) {
  const [note, write] = useState("");
  const invalid = new Set(
    s.events.filter((e) => e.label === "Undo").map((e) => e.target),
  );
  const valid = s.events.filter(
    (e) => e.label !== "Undo" && !invalid.has(e.id),
  );
  const latest = valid[0];
  const here = valid.filter((e) => e.scenario === s.scene.name && e.pose);
  const repeated = (label: string) =>
    here.find(
      (a) =>
        a.label === label &&
        here.some(
          (b) =>
            a !== b &&
            b.label === label &&
            Math.hypot(a.pose![0] - b.pose![0], a.pose![1] - b.pose![1]) <= 0.5,
        ),
    );
  const stuck = repeated("Stuck"),
    missed = repeated("Missed area"),
    m = s.mission;
  const slip = here.filter((e) => e.label === "Excessive wheel slip").length;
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
    send("event", {
      id: crypto.randomUUID(),
      label,
      note: note.trim(),
      ...extra,
    });
    write("");
  }
  return (
    <section>
      <h2>
        Teach <small>{s.active.toFixed(1)} s active</small>
      </h2>
      <label>
        Observation note
        <input
          maxLength={300}
          value={note}
          onChange={(e) => write(e.target.value)}
          placeholder="Optional · next label"
        />
      </label>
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
      <div className="advice">
        {stuck && (
          <p>
            Stuck twice within 0.5 m near{" "}
            {stuck
              .pose!.slice(0, 2)
              .map((n) => n.toFixed(2))
              .join(", ")}{" "}
            m. Inspect the obstacle and clearances before continuing.
          </p>
        )}
        {missed && (
          <p>
            Repeated missed material within 0.5 m. Try edge recovery in a new
            plan.{" "}
            <button
              disabled={
                !s.driver ||
                s.armed ||
                !!s.moving ||
                ["Paused", "Planning", "Waiting for bucket"].includes(s.phase)
              }
              onClick={review}
            >
              Enable recovery in draft
            </button>
          </p>
        )}
        {slip >= 2 && (
          <p>
            {slip} wheel slip reports. Check wheel diameter and trim against a
            measured reference before recalibrating.
          </p>
        )}
        {m && m.replacements > Math.floor(m.total / m.capacity) && (
          <p>
            {m.replacements} changes exceed the{" "}
            {Math.floor(m.total / m.capacity)} full loads estimated from
            collected volume. Check fill fraction and usable capacity.
          </p>
        )}
        {m && m.distance > 2 && m.productive / m.distance < 0.65 && (
          <p>
            Over 35% of travel was dry. Compare empty travel across routes and
            review station placement.
          </p>
        )}
      </div>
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
        <p>
          Latest 15 events · oldest first. Map numbers match this list for the
          current scenario. Corrections append to the original record.
        </p>
        {[...s.events].reverse().map((e, i) => (
          <p
            key={e.id}
            style={{ textDecoration: invalid.has(e.id) ? "line-through" : "" }}
          >
            #{i + 1} · {new Date(e.time * 1000).toLocaleTimeString()} ·{" "}
            {e.scenario} · {e.label} {e.note}{" "}
            {e.target &&
              s.events.some((x) => x.id === e.target) &&
              `for #${s.events.length - s.events.findIndex((x) => x.id === e.target)} `}
            {e.pass_number && ` · pass ${e.pass_number}`}
            {e.clearance != null && `${e.clearance} m`}
            {s.driver && (
              <button
                onClick={() => {
                  const note = prompt(
                    `Correction for ${e.label}`,
                    e.note || "",
                  );
                  if (note?.trim() && note.length <= 300)
                    record("Correction", { target: e.id, note });
                  else if (note) alert("Use 1–300 characters");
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
