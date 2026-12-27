import { useLayoutEffect, useRef, useState } from "react";
import type { State, Send } from "./types";
import { usePreference } from "./device";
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
export default function Drive({ s, send }: { s: State; send: Send }) {
  const [hold, setHold] = useState(true),
    [ms, setMs] = useState(200),
    [cap, setCap] = useState(35);
  const [input, setInput] = usePreference("input", ["Pad", "Stick"]);
  const joystick = input === "Stick";
  const [dead] = usePreference("dead", ["25%", "15%", "35%", "45%"]);
  const [gain] = usePreference("gain", ["Normal", "Gentle", "Quick"]);
  const stick = useRef<number | null>(null);
  const active = useRef<{ key: string; dir: string } | null>(null);
  const keys = useRef(new Set<string>());
  const mission = [
    "Running",
    "Paused",
    "Planning",
    "Waiting for bucket",
  ].includes(s.phase);
  const ready = s.driver && s.armed && !mission && !s.paused && !s.cancelling;
  function cancel(stop = false) {
    active.current = null;
    stick.current = null;
    if (s.driver || stop) send(stop ? "stop" : "cancel");
  }
  function press(key: string, dir: string, speed = cap) {
    if (!ready || document.hidden) return;
    if (active.current) {
      if (active.current.dir !== dir) cancel();
      return;
    }
    active.current = { key, dir };
    send("motion", { direction: dir, ms, cap: speed, hold });
  }
  function release(key: string) {
    if (active.current?.key === key) {
      active.current = null;
      if (hold) cancel();
    }
  }
  useLayoutEffect(() => {
    if (!ready) {
      active.current = null;
      stick.current = null;
    }
    if (!hold || !ready) return;
    const timer = setInterval(() => {
      if (active.current && !document.hidden)
        send("renew", { direction: active.current.dir });
    }, 50);
    return () => clearInterval(timer);
  }, [hold, ready]);
  useLayoutEffect(() => {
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
    window.addEventListener("orientationchange", lost);
    window.addEventListener("touchcancel", lost);
    document.addEventListener("visibilitychange", lost);
    return () => {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      window.removeEventListener("blur", lost);
      window.removeEventListener("pagehide", lost);
      window.removeEventListener("orientationchange", lost);
      window.removeEventListener("touchcancel", lost);
      document.removeEventListener("visibilitychange", lost);
    };
  });
  return (
    <section
      className="console"
      data-fault={s.fault !== "normal"}
      data-armed={s.armed}
      data-step={!hold}
    >
      <h2>
        {mission
          ? `${s.driver ? "Mission" : "Observer"} · ${s.phase}`
          : s.paused
            ? "Paused"
            : s.driver
              ? s.armed
                ? s.moving
                  ? "Moving · Armed"
                  : "Ready · Armed"
                : "Control claimed · Disarmed"
              : s.taken
                ? s.armed
                  ? "Observer · Armed"
                  : "Observer · Control in use"
                : "Observer · Ready to claim"}{" "}
        <small>{s.moving || s.result}</small>
      </h2>
      <div className="hint">
        {s.fault !== "normal"
          ? `Fault: ${s.fault} · Select normal in Studio → Simulator`
          : mission
            ? "Studio controls coverage · STOP interrupts"
            : s.paused
              ? "Resume simulation to continue"
              : !s.driver
                ? s.taken
                  ? "Control in use · Monitor or press STOP"
                  : "Take control to unlock Arm"
                : !s.armed
                  ? "Stopped · Arm to enable movement"
                  : hold
                    ? "Hold to move · Release to stop"
                    : "Tap for one precision step"}
      </div>
      <div className="wrap">
        <button
          className={!s.taken ? "primary" : ""}
          disabled={(s.taken && !s.driver) || s.armed}
          onClick={() => send(s.driver ? "release" : "take")}
        >
          {s.driver ? "Release" : "Take control"}
        </button>
        <button
          className={s.driver && !s.armed && !mission ? "primary" : ""}
          disabled={!s.driver || mission}
          onClick={() =>
            s.paused ? send("resume") : s.armed ? cancel(true) : send("arm")
          }
        >
          {s.paused ? "Resume" : s.armed ? "Disarm" : "Arm"}
        </button>
        <button
          onClick={() => {
            if (active.current || s.moving) cancel();
            setHold(!hold);
          }}
        >
          Mode: {hold ? "Hold" : "Step"}
        </button>
      </div>
      <div className="speeds">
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
        <select
          aria-label="Speed preset"
          value={[15, 35, 60].includes(cap) ? cap : ""}
          onChange={(e) => {
            if (active.current || s.moving) cancel();
            setCap(+e.target.value);
          }}
        >
          <option disabled value="">
            Custom
          </option>
          <option value="15">Fine</option>
          <option value="35">Normal</option>
          <option value="60">Fast</option>
        </select>
      </div>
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
      <div className="pad" onContextMenu={(e) => e.preventDefault()}>
        <button
          className="switch"
          onClick={() => {
            if (active.current || s.moving) cancel();
            setInput(joystick ? "Pad" : "Stick");
          }}
        >
          {joystick ? "Pad" : "Stick"}
        </button>
        {joystick ? (
          <button
            disabled={!ready}
            className="stick"
            aria-label="Four-way joystick"
            onPointerDown={(e) => {
              if (
                !e.isPrimary ||
                e.button !== 0 ||
                active.current ||
                stick.current !== null
              )
                return;
              stick.current = e.pointerId;
              e.currentTarget.setPointerCapture(e.pointerId);
            }}
            onPointerMove={(e) => {
              if (
                stick.current !== e.pointerId ||
                !e.currentTarget.hasPointerCapture(e.pointerId)
              )
                return;
              const rect = e.currentTarget.getBoundingClientRect(),
                x = e.clientX - rect.left - rect.width / 2,
                y = e.clientY - rect.top - rect.height / 2;
              const radius = (Math.hypot(x, y) * 2) / rect.width,
                zone = parseInt(dead) / 100;
              if (radius <= zone) {
                if (active.current) cancel();
                return;
              }
              const dir =
                Math.abs(x) > Math.abs(y)
                  ? x > 0
                    ? "right"
                    : "left"
                  : y > 0
                    ? "reverse"
                    : "forward";
              const fraction = Math.min(
                1,
                ((radius - zone) / (1 - zone)) *
                  (gain === "Quick" ? 1.6 : gain === "Gentle" ? 0.65 : 1),
              );
              if (!active.current)
                press(
                  "p" + e.pointerId,
                  dir,
                  Math.max(5, Math.round(cap * fraction)),
                );
              else if (active.current.dir !== dir) cancel();
            }}
            onPointerUp={(e) => {
              stick.current = null;
              release("p" + e.pointerId);
            }}
            onPointerCancel={() => cancel()}
            onLostPointerCapture={(e) => {
              if (stick.current === e.pointerId) cancel();
            }}
          >
            <span style={{ width: dead, height: dead }} />
          </button>
        ) : (
          ["forward", "left", "reverse", "right"].map((d, i) => (
            <button
              key={d}
              disabled={!ready}
              aria-label={d}
              onPointerDown={(e) => {
                if (!e.isPrimary || e.button !== 0) {
                  cancel();
                  return;
                }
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
          ))
        )}
      </div>
      <div className="ranges">
        {s.ranges.map((v, i) => (
          <span key={i}>
            {i ? "R" : "L"} · {v == null ? "No echo" : `${v} cm`}
          </span>
        ))}
        <span>{s.rangeFresh ? "Sim · fresh" : "Sim · last sample"}</span>
      </div>
    </section>
  );
}
