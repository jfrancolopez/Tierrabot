import { useEffect, useState } from "react";

// Only device preferences are persisted. Control state always comes from a new session.
export function usePreference(name: string, choices: string[]) {
  const key = "tierra.ui." + name;
  const [value, set] = useState(() => {
    const saved = localStorage.getItem(key);
    return saved && choices.includes(saved) ? saved : choices[0];
  });
  return [
    value,
    (next: string) => {
      if (!choices.includes(next)) return;
      localStorage.setItem(key, next);
      set(next);
      window.dispatchEvent(new Event("tierra-preference"));
    },
  ] as const;
}
export function useDisplay() {
  const [wake, status] = useState("");
  useEffect(() => {
    let lock: WakeLockSentinel | undefined,
      serial = 0;
    function update() {
      const id = ++serial;
      document.documentElement.dataset.contrast =
        localStorage.getItem("tierra.ui.contrast") === "Daylight"
          ? "high"
          : "normal";
      document.documentElement.dataset.hand =
        localStorage.getItem("tierra.ui.hand") === "Left" ? "left" : "right";
      const enabled = localStorage.getItem("tierra.ui.screen") === "Keep awake";
      if (!navigator.wakeLock) {
        status("Wake lock unavailable · use your device settings");
        return;
      }
      if (!enabled || document.hidden) {
        void lock?.release().catch(() => {});
        lock = undefined;
        status(enabled ? "Screen lock released" : "");
        return;
      }
      if (lock && !lock.released) return;
      navigator.wakeLock
        .request("screen")
        .then((l) => {
          if (id !== serial) {
            void l.release().catch(() => {});
            return;
          }
          lock = l;
          status("Screen awake");
          l.addEventListener("release", () => {
            if (lock === l) status("Wake lock released · check screen timeout");
          });
        })
        .catch(() => {
          if (id === serial) status("Wake lock denied · check screen timeout");
        });
    }
    update();
    window.addEventListener("tierra-preference", update);
    document.addEventListener("visibilitychange", update);
    return () => {
      serial++;
      void lock?.release().catch(() => {});
      window.removeEventListener("tierra-preference", update);
      document.removeEventListener("visibilitychange", update);
    };
  }, []);
  return wake;
}
