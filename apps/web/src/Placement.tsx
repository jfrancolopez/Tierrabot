import { useState } from "react";
import type { State, Send, Scene, Options } from "./types";

export default function Placement({
  s,
  send,
  scene,
  options,
  profile = false,
}: {
  s: State;
  send: Send;
  scene: Scene;
  options: Options;
  profile?: boolean;
}) {
  const [request, set] = useState({ id: "", input: "" });
  const input = JSON.stringify([scene, options]);
  const proposal =
    s.analysis?.id === request.id && input === request.input
      ? s.analysis
      : null;
  const disabled =
    !s.driver ||
    s.armed ||
    !!s.moving ||
    ["Planning", "Paused", "Waiting for bucket"].includes(s.phase);
  return (
    <details>
      <summary>Automatic start placement</summary>
      <p>
        Checks the requested center against wall clearance, turning envelope,
        tool offset and exclusions. Only a confirmed simulation reset moves the
        start.
      </p>
      <button
        type="button"
        disabled={disabled}
        onClick={() => {
          const id = crypto.randomUUID();
          set({ id, input });
          send("analyze", { id, draft: scene, options });
        }}
      >
        Find nearest valid start
      </button>
      {proposal?.error && (
        <p role="alert">
          {proposal.error}. Check room size, obstacles and the space needed to
          turn. Try a different corner or a smaller profile.
        </p>
      )}
      {proposal?.start && (
        <>
          <p>
            Proposed center{" "}
            {proposal.start
              .slice(0, 2)
              .map((n) => n.toFixed(3))
              .join(", ")}{" "}
            m · shift {proposal.shift?.toFixed(3)} m · pivot radius{" "}
            {proposal.radius?.toFixed(3)} m.
          </p>
          <button
            type="button"
            disabled={disabled}
            onClick={() => {
              if (
                scene.name !== s.scene.name &&
                s.scenes.includes(scene.name)
              ) {
                alert("Choose an unused scenario name");
                return;
              }
              send("configure", {
                scene: { ...scene, start: proposal.start },
                options,
                save_profile: profile,
              });
              set({ id: "", input: "" });
            }}
          >
            Apply automatic start & restart
          </button>
        </>
      )}
    </details>
  );
}
