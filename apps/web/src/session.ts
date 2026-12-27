import { useEffect, useRef, useState, useCallback } from "react";
import type { State, Pose, Send } from "./types";

function append(path: Pose[] | undefined, p: Pose) {
  const last = path?.at(-1);
  if (path && last && p.every((n, i) => n === last[i])) return path;
  return [...(path?.slice(-399) ?? []), p];
}

export function useSession(studio: boolean) {
  const detailed = useRef(studio);
  detailed.current = studio;
  const [state, set] = useState<State | null>(null),
    [notice, tell] = useState(""),
    [connecting, busy] = useState(false),
    [latency, rtt] = useState<number | null>(null);
  const link = useRef<WebSocket | null>(null),
    latest = useRef<State | null>(null),
    received = useRef(0),
    seq = useRef(0);
  const pending = useRef(new Map<number, { op: string; at: number }>());
  const [cancelling, settle] = useState(false);
  function disconnect() {
    link.current?.close();
    link.current = null;
    latest.current = null;
    pending.current.clear();
    settle(false);
    set(null);
    rtt(null);
    busy(false);
  }
  function connect(key: string) {
    disconnect();
    busy(true);
    tell("");
    const url = new URL("/ws?compact=1", location.href);
    url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
    const socket = new WebSocket(url);
    const opened = performance.now();
    let previousTelemetry = "";
    link.current = socket;
    received.current = performance.now();
    socket.onopen = () => {
      if (socket !== link.current) return;
      socket.send(JSON.stringify({ v: 1, type: "hello", key }));
      key = "";
    };
    socket.onclose = () => {
      if (socket === link.current) {
        disconnect();
        tell("Session ended · reconnect with your key");
      }
    };
    socket.onmessage = (e) => {
      if (socket !== link.current) return;
      let msg;
      try {
        msg = JSON.parse(e.data);
      } catch {
        disconnect();
        tell("Invalid server response");
        return;
      }
      if (
        !msg ||
        msg.v !== 1 ||
        (msg.type === "telemetry" &&
          latest.current &&
          (latest.current.epoch !== msg.epoch ||
            latest.current.version !== msg.version ||
            latest.current.mode !== msg.mode))
      ) {
        disconnect();
        tell("Server changed · reload before connecting");
        return;
      }
      if (msg.type === "telemetry") {
        // Cancel invalidates all prior motion tickets. Require an acknowledged
        // cancel followed by fresh telemetry before accepting a new press.
        if (
          !Array.from(pending.current.values()).some((e) => e.op === "cancel")
        )
          settle(false);
        busy(false);
        received.current = performance.now();
        const prev = latest.current;
        if (!prev) rtt(Math.round(performance.now() - opened));
        const s: State = { ...prev, ...msg };
        if (s.mode === "simulation") {
          const same = prev?.run === s.run;
          s.trail = append(same ? prev?.trail : undefined, s.pose);
          s.actualTrail = append(same ? prev?.actualTrail : undefined, s.truth);
        }
        latest.current = s;
        // Keep tickets current without repainting idle controls at every heartbeat.
        const identity = JSON.stringify({
          ...msg,
          ticket: undefined,
          sampled: undefined,
        });
        if (identity !== previousTelemetry) set(s);
        previousTelemetry = identity;
        if (socket.readyState === 1 && socket.bufferedAmount < 8192)
          socket.send(
            JSON.stringify({
              v: 1,
              type: "heartbeat",
              studio: detailed.current,
              ticket: s.ticket,
              epoch: s.epoch,
            }),
          );
      } else {
        const entry = pending.current.get(msg.seq);
        pending.current.delete(msg.seq);
        if (entry && entry.op !== "renew") {
          rtt(Math.round(performance.now() - entry.at));
          tell(
            msg.result === "Stopped"
              ? "STOP acknowledged"
              : msg.result === "OK"
                ? ((
                    {
                      take: "Control claimed",
                      release: "Control released",
                      arm: "Armed",
                      cancel: "Stopped",
                      mark: "Marker added",
                      motion: "Motion accepted",
                    } as Record<string, string>
                  )[entry.op] ?? `${entry.op} · OK`)
                : msg.result,
          );
        } else if (entry?.op !== "renew" && msg.result !== "OK")
          tell(msg.result);
      }
    };
  }
  const send: Send = useCallback((op, fields = {}) => {
    const w = link.current,
      s = latest.current;
    if (!s || w?.readyState !== 1) return;
    if (op === "cancel") {
      if (Array.from(pending.current.values()).some((e) => e.op === "cancel"))
        return;
      settle(true);
    }
    if (
      op !== "stop" &&
      (w.bufferedAmount > 8192 ||
        pending.current.size >= 32 ||
        performance.now() - received.current > 650)
    ) {
      disconnect();
      tell("Connection stale · reconnect");
      return;
    }
    // Reserve a single emergency command even when the normal window is full.
    if (
      op === "stop" &&
      (w.bufferedAmount > 8192 || pending.current.size >= 32)
    ) {
      if (!Array.from(pending.current.values()).some((e) => e.op === "stop"))
        w.send(
          JSON.stringify({
            v: 1,
            op,
            epoch: s.epoch,
            ticket: s.ticket,
            seq: ++seq.current,
          }),
        );
      disconnect();
      tell("Link overloaded · STOP unconfirmed");
      return;
    }
    const id = ++seq.current;
    pending.current.set(id, { at: performance.now(), op });
    const body = JSON.stringify({
      ...fields,
      v: 1,
      epoch: s.epoch,
      ticket: s.ticket,
      op,
      seq: id,
    });
    if (new TextEncoder().encode(body).length > 32768) {
      pending.current.delete(id);
      tell("Document too large · simplify geometry or elevation data");
      return;
    }
    w.send(body);
  }, []);
  useEffect(() => {
    function hide() {
      if (!link.current) return;
      if (latest.current?.driver) send("stop");
      disconnect();
      tell("Session closed · reconnect as observer");
    }
    function visibility() {
      if (document.hidden) hide();
    }
    document.addEventListener("visibilitychange", visibility);
    window.addEventListener("pagehide", hide);
    window.addEventListener("offline", hide);
    const timer = setInterval(() => {
      if (
        link.current &&
        performance.now() - received.current > (latest.current ? 650 : 6000)
      ) {
        disconnect();
        tell("No fresh server data");
      }
    }, 100);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", visibility);
      window.removeEventListener("pagehide", hide);
      window.removeEventListener("offline", hide);
      link.current?.close();
    };
  }, []);
  return {
    state: state && cancelling ? { ...state, cancelling } : state,
    connect,
    connecting,
    notice,
    latency,
    send,
    disconnect,
  };
}
