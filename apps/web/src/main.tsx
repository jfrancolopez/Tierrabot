import { lazy, Suspense, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { useSession } from "./session";
import Controls from "./Controls";
import type { State, Send } from "./types";
import "./style.css";
import { useDisplay, usePreference } from "./device";

const Studio = lazy(() => import("./Studio"));
const Settings = lazy(() => import("./Settings"));
const Bench = lazy(() => import("./Bench"));
const MapView = lazy(() => import("./MapView"));
const routes = ["Drive", "Studio", "Settings", "Diagnostics"];
function initial() {
  const explicit = routes.find(
    (r) => "/" + r.toLowerCase() === location.pathname,
  );
  if (explicit) return explicit;
  const pref = localStorage.getItem("tierra.view");
  if (pref === "Drive" || pref === "Studio") return pref;
  return Math.min(innerWidth, innerHeight) <= 480 ||
    (navigator.maxTouchPoints && matchMedia("(pointer:coarse)").matches)
    ? "Drive"
    : "Studio";
}
function Drive({ s, send }: { s: State; send: Send }) {
  const [view, setView] = usePreference("map", ["off", "on"]);
  const map = view === "on";
  return (
    <main className="drive">
      <Controls s={s} send={send} />
      <div className="quick">
        <div className="ranges">
          <span className="profile" title={s.scene.robot.name}>
            {s.scene.robot.name}
          </span>
          <span>
            {s.pose[0].toFixed(2)}, {s.pose[1].toFixed(2)} m
          </span>
        </div>
        <div className="actions">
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
            Mark home
          </button>
          <button
            aria-expanded={map}
            onClick={() => setView(map ? "off" : "on")}
          >
            {map ? "Hide map" : "Map"}
          </button>
          {["Bucket full", "Stuck", "Pass complete"].map((label) => (
            <button
              key={label}
              disabled={!s.driver && label === "Pass complete"}
              onClick={() => send("event", { label, id: crypto.randomUUID() })}
            >
              {label}
            </button>
          ))}
        </div>
        {map && (
          <Suspense fallback="Loading map…">
            <MapView s={s} mini />
          </Suspense>
        )}
      </div>
    </main>
  );
}
function App() {
  const wake = useDisplay();
  const [route, change] = useState(initial);
  const {
    state: s,
    connect,
    connecting,
    notice,
    latency,
    send,
    disconnect,
  } = useSession(route === "Studio" || route === "Settings");
  const sim = s?.mode === "simulation";
  useEffect(() => {
    const back = () => {
      if (s?.driver) send("stop");
      change(initial());
    };
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, [s?.driver, send]);
  useEffect(() => {
    document.title = `TierraBot · ${route}`;
    const key = (e: KeyboardEvent) => {
      if (sim && e.key === " " && !["Drive", "Studio"].includes(route)) {
        e.preventDefault();
        send("stop");
      }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [route, sim, send]);
  if (!s)
    return (
      <main className="login">
        <div className="brand">
          TIERRA<span>BOT</span> / {route}
        </div>
        <h1>Operator access</h1>
        <p>{connecting ? "Connecting…" : "Disconnected · No live controls"}</p>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            connect(String(new FormData(e.currentTarget).get("key")));
            e.currentTarget.reset();
          }}
        >
          <label>
            Access key
            <input
              name="key"
              type="password"
              autoComplete="off"
              disabled={connecting}
              required
            />
          </label>
          <button className="primary" disabled={connecting}>
            Connect
          </button>
        </form>
        <output role="status">{notice}</output>
        <p>
          Connect as an observer. Take control and arm separately in simulation.
          {notice &&
            " Check Wi-Fi and re-enter your key. Motion never resumes on reconnect."}
        </p>
      </main>
    );
  return (
    <>
      <header>
        <b className="brand">
          TIERRA<span>BOT</span>
        </b>
        <strong>
          {sim ? "SIMULATION" : s.mode === "bench" ? "BENCH" : "PTY TEST"}
        </strong>
        {sim && (
          <select
            aria-label="Interface"
            value={route}
            onChange={(e) => {
              if (s.driver && (s.armed || s.phase === "Running")) {
                send("stop");
                return;
              }
              const r = e.target.value;
              history.pushState(null, "", "/" + r.toLowerCase());
              change(r);
              scrollTo(0, 0);
            }}
          >
            {routes.map((r) => (
              <option key={r}>{r}</option>
            ))}
          </select>
        )}
        <button
          className="logout"
          onClick={() => {
            if (s.driver) send("stop");
            disconnect();
          }}
        >
          Exit
        </button>
      </header>
      <div className="link">
        <span title={s.version}>
          ● Connected {latency !== null && `· ${latency} ms`}
        </span>
        <output role="status">
          {notice === "Planning" || notice === "Analyzing" ? s.phase : notice}
        </output>
      </div>
      {sim && ["Settings", "Diagnostics"].includes(route) && (
        <div className="access">
          <button
            disabled={!s.driver && s.taken}
            onClick={() => send(s.driver ? "release" : "take")}
          >
            {s.driver ? "Release" : "Take control"}
          </button>{" "}
          {s.driver ? "Control claimed" : "Observer"} ·{" "}
          {s.armed ? "Armed" : "Disarmed"}
        </div>
      )}
      <Suspense fallback={<p>Loading {route}…</p>}>
        {!sim || route === "Diagnostics" ? (
          <Bench s={s} />
        ) : route === "Settings" ? (
          <Settings key={s.run} s={s} send={send} wake={wake} />
        ) : route === "Studio" ? (
          <Studio s={s} send={send} />
        ) : (
          <Drive s={s} send={send} />
        )}
      </Suspense>
      {sim && (
        <button
          className="stop"
          onPointerDown={() => send("stop")}
          onClick={(e) => {
            if (!e.detail) send("stop");
          }}
        >
          STOP <span>· Space</span>
        </button>
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
