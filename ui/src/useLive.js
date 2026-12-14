import { useCallback, useEffect, useState } from "react";
import { displayObservations, verificationDeadline } from "./workspace.js";
import { request } from "./api.js";
export function useLive() {
  const [state, setState] = useState(null);
  const [connection, setConnection] = useState("Connecting");
  const accept = useCallback((next) => {
    if (!Array.isArray(next?.events) || !next?.clock_at) return;
    setState((prev) =>
      !prev || next.snapshot_monotonic >= prev.snapshot_monotonic
        ? { ...next, displayDeadline: verificationDeadline(next) }
        : prev,
    );
  }, []);
  useEffect(() => {
    let socket,
      retry,
      watchdog,
      stopped = false;
    const resetWatchdog = () => {
      clearTimeout(watchdog);
      watchdog = setTimeout(() => {
        setConnection("Reconnecting");
        setState(null);
        socket?.close();
      }, 3000);
    };
    async function connect() {
      let ticket;
      try {
        ({ ticket } = await request("/api/ws-ticket"));
      } catch {
        if (!stopped) {
          setConnection("Reconnecting");
          retry = setTimeout(connect, 1500);
        }
        return;
      }
      if (stopped) return;
      socket = new WebSocket(
        `${location.protocol === "https:" ? "wss:" : "ws:"}//${location.host}/ws`,
        ["ds-auth", ticket],
      );
      resetWatchdog();
      socket.onmessage = ({ data }) => {
        if (stopped) return;
        try {
          const snapshot = JSON.parse(data);
          if (!Array.isArray(snapshot?.events) || !snapshot.clock_at) return;
          accept(snapshot);
          setConnection("Live");
          resetWatchdog();
        } catch {}
      };
      socket.onerror = () => socket.close();
      socket.onclose = (event) => {
        if (event.code === 1008) {
          expired();
          return;
        }
        clearTimeout(watchdog);
        if (!stopped) {
          setState(null);
          setConnection("Reconnecting");
          retry = setTimeout(connect, 1500);
        }
      };
    }
    const expired = () => {
      stopped = true;
      clearTimeout(retry);
      clearTimeout(watchdog);
      socket?.close();
      setState(null);
      setConnection("Sign in required");
    };
    window.addEventListener("examiner-expired", expired);
    connect();
    return () => {
      window.removeEventListener("examiner-expired", expired);
      stopped = true;
      clearTimeout(retry);
      clearTimeout(watchdog);
      if (socket) {
        socket.onmessage = socket.onerror = socket.onclose = null;
        socket.close();
      }
    };
  }, [accept]);
  const [, refresh] = useState(0);
  const view = displayObservations(connection === "Live" ? state : null);
  useEffect(() => {
    if (view.next === null) return;
    const timer = setTimeout(
      () => refresh((v) => v + 1),
      Math.max(0, view.next - Date.now()) + 1,
    );
    return () => clearTimeout(timer);
  }, [view.next]);
  return { state: view.snapshot, connection, accept };
}
