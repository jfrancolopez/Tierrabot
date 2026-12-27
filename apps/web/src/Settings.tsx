import { useState } from "react";
import type { State, Robot, Send } from "./types";
import { Num, Units, useUnits } from "./Fields";
import { degrees, radians } from "./units";
import Placement from "./Placement";

const measurements: Record<string, string> = {
  encoder_ppr: "Encoder pulses / revolution",
  gear_ratio: "Gear ratio",
  min_pwm: "Minimum effective PWM",
  current_a: "Motor limit (A)",
  voltage_v: "Battery (V)",
  stopping_m: "Stopping distance (m)",
};
import { usePreference } from "./device";
function Preference({
  name,
  title,
  values,
}: {
  name: string;
  title: string;
  values: string[];
}) {
  const [v, set] = usePreference(name, values);
  return (
    <label>
      {title}
      <select
        aria-label={title}
        value={v}
        onChange={(e) => set(e.target.value)}
      >
        {values.map((x) => (
          <option key={x}>{x}</option>
        ))}
      </select>
    </label>
  );
}
export default function Settings({
  s,
  send,
  wake,
}: {
  s: State;
  send: Send;
  wake: string;
}) {
  const [unit, set] = useUnits();
  const [r, change] = useState(s.scene.robot);
  const [pref, prefer] = useState(
    localStorage.getItem("tierra.view") || "Auto",
  );
  function edit(p: Partial<Robot>) {
    change({ ...r, ...p });
  }
  const lengths = {
    length: "Chassis length",
    width: "Chassis width",
    diameter: "Wheel diameter",
    track: "Drive wheel spacing",
    axle: "Rear axle X (≤ 0)",
    range_m: "Sensor maximum",
    noise: "Noise σ",
    conveyor: "Conveyor width",
  };
  const limits = {
    speed: "Maximum m/s",
    turn: "Turn limit rad/s",
    acceleration: "Acceleration m/s²",
    deceleration: "Step deceleration m/s²",
    left: "Left trim ×",
    right: "Right trim ×",
    slip: "Wheel slip (0–1)",
    battery_wh: "Battery capacity Wh",
  };
  return (
    <main className="settings">
      <section>
        <h2>Device preferences</h2>
        <label>
          Open / with
          <select
            value={pref}
            onChange={(e) => {
              prefer(e.target.value);
              localStorage.setItem("tierra.view", e.target.value);
            }}
          >
            {["Auto", "Drive", "Studio"].map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        </label>
        <Units unit={unit} set={set} />
        <Preference
          name="hand"
          title="Steering hand"
          values={["Right", "Left"]}
        />
        <Preference
          name="contrast"
          title="Contrast"
          values={["Graphite", "Daylight"]}
        />
        <Preference
          name="gain"
          title="Stick sensitivity"
          values={["Normal", "Gentle", "Quick"]}
        />
        <Preference
          name="dead"
          title="Stick dead zone"
          values={["25%", "15%", "35%", "45%"]}
        />
        <p>
          Drag past the dead zone. Sensitivity sets the initial speed from stick
          travel, limited by the speed cap. Release and drag again to change
          speed.
        </p>
        <Preference
          name="screen"
          title="Screen"
          values={["System timeout", "Keep awake"]}
        />
        <p>
          {wake} · Screen wake is optional and may end at any time. Locking
          disconnects the controller when the browser hides the page.
        </p>
        <details>
          <summary>Install on your device</summary>
          <p>
            On trusted HTTPS, open /drive in Safari, tap Share → Add to Home
            Screen, then Add. On a laptop use the browser install option or
            bookmark /drive. A live connection and access key are required every
            time.
          </p>
          <p>Server version · {s.version}</p>
        </details>
        <h2>Robot profile · Simulation</h2>
        <p>
          Active: {s.scene.robot.name} / {s.scene.name}. Saving applies to this
          scenario and restarts it. Other scenarios keep their copies.
        </p>
        <label>
          Load profile
          <select
            value=""
            onChange={(e) => {
              const selected = s.robots.find(
                (item) => item.name === e.target.value,
              );
              if (selected) change(selected);
            }}
          >
            <option value="">Choose…</option>
            {s.robots.map((item) => (
              <option key={item.name}>{item.name}</option>
            ))}
          </select>
        </label>
        <button onClick={() => change(s.defaults.robot)}>
          Reset to defaults
        </button>
        <button
          onClick={() => {
            const link = document.createElement("a");
            link.href = URL.createObjectURL(
              new Blob([JSON.stringify(r, null, 2)], {
                type: "application/json",
              }),
            );
            link.download = "simulation-profile.json";
            link.click();
            setTimeout(() => URL.revokeObjectURL(link.href), 1000);
          }}
        >
          Export JSON
        </button>
        <label>
          Import and apply profile
          <input
            type="file"
            accept=".json"
            disabled={!s.driver || s.armed}
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              try {
                if (f.size > 8000) throw Error();
                const robot = JSON.parse(await f.text());
                if (!robot?.name || !Array.isArray(robot.sensors))
                  throw Error();
                if (
                  confirm(
                    "Validate and apply imported simulation profile? This restarts the scenario.",
                  )
                )
                  send("configure", {
                    scene: { ...s.scene, robot },
                    save_profile: true,
                  });
              } catch {
                alert("Invalid profile file");
              }
            }}
          />
        </label>
      </section>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          send("configure", {
            scene: { ...s.scene, robot: r },
            save_profile: true,
          });
        }}
      >
        <fieldset disabled={!s.driver || s.armed}>
          <label>
            Profile name
            <input
              required
              maxLength={40}
              value={r.name}
              onChange={(e) => edit({ name: e.target.value })}
            />
          </label>
          <p>
            Change the name to save a copy. Two driven wheels and passive front
            casters. Zero axle offset keeps the original centred model. Zero
            ramp means instantaneous.
          </p>
          {Object.entries({ ...lengths, ...limits }).map(([key, title]) => (
            <Num
              key={key}
              title={title}
              value={r[key as keyof Robot] as number | null}
              unit={key in lengths ? unit : undefined}
              optional={["battery_wh", "conveyor"].includes(key)}
              set={(n) => edit({ [key]: Number.isFinite(n) ? n : null })}
            />
          ))}
          {(["reverse_left", "reverse_right"] as const).map((k) => (
            <label key={k}>
              Invert simulated {k.split("_")[1]} motor
              <input
                type="checkbox"
                checked={r[k]}
                onChange={(e) => edit({ [k]: e.target.checked })}
              />
            </label>
          ))}
          <label>
            Bucket
            <select
              value={r.bucket_gal}
              onChange={(e) => edit({ bucket_gal: +e.target.value })}
            >
              <option value="5">5 US gal</option>
              <option value="10">10 US gal</option>
            </select>
          </label>
          {r.sensors.map((sensor, i) => (
            <details key={i}>
              <summary>
                {i ? "Right" : "Left"} sensor · x forward, y left
              </summary>
              {(["x", "y", "angle"] as const).map((k) => (
                <Num
                  key={k}
                  title={k === "angle" ? "Angle °" : k}
                  value={k === "angle" ? degrees(sensor[k]) : sensor[k]}
                  unit={k === "angle" ? undefined : unit}
                  set={(n) =>
                    edit({
                      sensors: r.sensors.map((t, j) =>
                        j !== i
                          ? t
                          : { ...t, [k]: k === "angle" ? radians(n) : n },
                      ),
                    })
                  }
                />
              ))}
            </details>
          ))}
          <details>
            <summary>Physical calibration · notes only</summary>
            <p>
              Blank means uncalibrated. These entries never control the
              simulator, Pi or Arduino.
            </p>
            {Object.entries(measurements).map(([k, title]) => (
              <Num
                key={k}
                title={title}
                optional
                value={r.measured[k]}
                set={(n) =>
                  edit({
                    measured: {
                      ...r.measured,
                      [k]: Number.isFinite(n) ? n : null,
                    },
                  })
                }
              />
            ))}
          </details>
          {s.options && (
            <Placement
              s={s}
              send={send}
              scene={{ ...s.scene, robot: r }}
              options={{
                ...s.options,
                width: r.conveyor ?? s.options.width,
                offset: r.length / 2,
                gallons: r.bucket_gal,
              }}
              profile
            />
          )}
          <button className="primary">Save profile & restart</button>
        </fieldset>
      </form>
    </main>
  );
}
