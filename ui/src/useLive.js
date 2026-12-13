import { useCallback, useEffect, useState } from 'react';
import { request } from './api.js';
export function useLive() {
  const [state, setState] = useState(null);
  const [connection, setConnection] = useState('Connecting');
  const accept = useCallback(next => {
    if (!Array.isArray(next?.events) || !next?.clock_at) return;
    setState(prev => !prev || next.snapshot_monotonic >= prev.snapshot_monotonic ? next : prev);
  }, []);
  useEffect(() => {
    let socket, retry, watchdog, stopped = false;
    const kickoff = async () => { try { const next = await request('/api/state'); if (!stopped) accept(next); } catch {} };
    const resetWatchdog = () => {
      clearTimeout(watchdog);
      watchdog = setTimeout(() => socket?.close(), 6500);
    };
    async function connect() {
      kickoff();
      let ticket;
      try { ({ticket} = await request('/api/ws-ticket')); }
      catch { if (!stopped) { setConnection('Reconnecting'); retry = setTimeout(connect, 1500); } return; }
      if (stopped) return;
      socket = new WebSocket(`${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}/ws`, ['ds-auth', ticket]);
      resetWatchdog();
      socket.onmessage = ({data}) => {
        try {
          const snapshot = JSON.parse(data);
          if (!Array.isArray(snapshot?.events) || !snapshot.clock_at) return;
          accept(snapshot); setConnection('Live'); resetWatchdog();
        } catch {}
      };
      socket.onerror = () => socket.close();
      socket.onclose = () => {
        clearTimeout(watchdog);
        if (!stopped) { setState(null); setConnection('Reconnecting'); retry = setTimeout(connect, 1500); }
      };
    }
    connect();
    return () => {
      stopped = true;
      clearTimeout(retry); clearTimeout(watchdog);
      if (socket) { socket.onmessage = socket.onerror = socket.onclose = null; socket.close(); }
    };
  }, [accept]);
  return { state: connection === 'Live' ? state : null, connection, accept };
}
