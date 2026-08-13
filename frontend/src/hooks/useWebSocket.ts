import { useEffect, useRef, useCallback } from "react";
import type { WsRequest, CompilerStep } from "../types";

const WS_URL = `ws://${window.location.hostname}:8000/ws/compile`;

export function useWebSocket(onMessage: (msg: CompilerStep) => void) {
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => console.log("WebSocket connected");
    ws.onmessage = (event) => {
      const msg: CompilerStep = JSON.parse(event.data);
      onMessage(msg);
    };
    ws.onclose = () => console.log("WebSocket disconnected");

    return () => ws.close();
  }, [onMessage]);

  const send = useCallback((req: WsRequest) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(req));
    }
  }, []);

  return send;
}
