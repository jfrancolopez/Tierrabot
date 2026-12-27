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
  function disconnect() {
    link.current?.close();
    link.current = null;
    latest.current = null;
    pending.current.clear();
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
    let previousTelemetry = "";
    link.current = socket;
    received.current = performance.now();
    socket.onopen = () => {
      socket.send(JSON.stringify({ v: 1, type: "hello", key }));
      key = "";
    };
    socket.onclose = () => {
      if (socket === link.current) {
        disconnect();
        tell("Disconnected · check key and connection");
      }
    };
    socket.onmessage = (e) => {
      if (socket !== link.current) return;
      const msg = JSON.parse(e.data);
      if (msg.type === "telemetry") {
        busy(false);
        received.current = performance.now();
        const prev = latest.current;
        const s: State = { ...prev, ...msg };
        if (s.mode === "simulation") {
          const same = prev?.run === s.run;
          s.trail = append(same ? prev?.trail : undefined, s.pose);
          s.actualTrail = append(same ? prev?.actualTrail : undefined, s.truth);
        }
        latest.current = s;
        // Keep tickets current without repainting idle controls at every heartbeat.
        const identity = JSON.stringify({ ...msg, ticket: undefined });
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
                ? `${entry.op} · OK`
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
    if (w.bufferedAmount > 8192 || performance.now() - received.current > 650) {
      disconnect();
      tell("Connection stale · reconnect");
      return;
    }
    if (pending.current.size >= 32)
      pending.current.delete(pending.current.keys().next().value!);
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
      link.current?.close();
    };
  }, []);
  return { state, connect, connecting, notice, latency, send, disconnect };
}
