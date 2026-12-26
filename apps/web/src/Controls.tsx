import { useEffect, useRef, useState } from "react";
import type { State, Send } from "./types";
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
    [cap, setCap] = useState(35),
    [joystick, setJoystick] = useState(false);
  const active = useRef<{ key: string; dir: string } | null>(null);
  const keys = useRef(new Set<string>());
  const mission = [
    "Running",
    "Paused",
    "Planning",
    "Waiting for bucket",
  ].includes(s.phase);
  const ready = s.driver && s.armed && !mission;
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
    }, 50);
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
    <section className="console">
      <h2>
        {mission
          ? `Mission · ${s.phase}`
          : s.paused
            ? "Paused"
            : s.driver
              ? s.armed
                ? s.moving
                  ? "Moving · Armed"
                  : "Ready · Armed"
                : "Control claimed · Disarmed"
              : s.taken
                ? "Observer · Control in use"
                : "Observer · Disarmed"}{" "}
        <small>{s.moving || s.result}</small>
      </h2>
      <div className="hint">
        {s.fault !== "normal" && `Fault: ${s.fault} · `}
        {mission
          ? "Studio controls coverage · STOP interrupts"
          : s.paused
            ? "Resume simulation to continue"
            : !s.driver
              ? s.taken
                ? "Monitor or press STOP"
                : "2 / 3   Take control to unlock Arm"
              : !s.armed
                ? "3 / 3   Arm to enable movement"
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
          className={s.driver && !s.armed ? "primary" : ""}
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
      <div className="pad" onContextMenu={(e) => e.preventDefault()}>
        <button
          className="switch"
          onClick={() => {
            if (active.current || s.moving) cancel();
            setJoystick(!joystick);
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
              e.currentTarget.setPointerCapture(e.pointerId);
            }}
            onPointerMove={(e) => {
              if (!e.currentTarget.hasPointerCapture(e.pointerId)) return;
              const rect = e.currentTarget.getBoundingClientRect(),
                x = e.clientX - rect.left - rect.width / 2,
                y = e.clientY - rect.top - rect.height / 2;
              if (Math.hypot(x, y) < 20) {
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
              if (!active.current) press("p" + e.pointerId, dir);
              else if (active.current.dir !== dir) cancel();
            }}
            onPointerUp={(e) => release("p" + e.pointerId)}
            onPointerCancel={() => cancel()}
            onLostPointerCapture={(e) => release("p" + e.pointerId)}
          >
            ✥
          </button>
        ) : (
          ["forward", "left", "reverse", "right"].map((d, i) => (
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
          ))
        )}
      </div>
      <div className="ranges">
        {s.ranges.map((v, i) => (
          <span key={i}>
            Front {i ? "R" : "L"} · {v == null ? "No echo" : `${v} cm`}
          </span>
        ))}
      </div>
    </section>
  );
}
