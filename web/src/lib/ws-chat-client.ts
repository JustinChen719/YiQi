import type { WsClientStatus } from "./types";
import type { GatewayEvent, GatewayEventChannel, GatewayEventName, WsInboundMessage } from "../generated/ws-protocol";

interface WsChatClientOptions {
  endpoint: string;
  reconnectDelayMs?: number;
  onStatus: (status: WsClientStatus) => void;
  onConnected: () => void;
  onDisconnected: () => void;
  onEvent: (event: GatewayEvent) => void;
  onParseError: (message: string) => void;
}

function asRecord(value: unknown): Record<string, unknown> | null {
  if (!value || typeof value !== "object") {
    return null;
  }
  return value as Record<string, unknown>;
}

function parseInboundMessage(raw: string): WsInboundMessage | null {
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    return null;
  }

  const obj = asRecord(data);
  if (!obj) {
    return null;
  }

  const type = obj.type;
  const event = obj.event;
  const seq = obj.seq;
  if (typeof type !== "string" || typeof event !== "string" || typeof seq !== "number") {
    return null;
  }

  const payload = asRecord(obj.data) || {};
  const requestId = typeof obj.request_id === "string" ? obj.request_id : null;
  const tsMs = typeof obj.ts_ms === "number" ? obj.ts_ms : Date.now();

  return {
    type: type as GatewayEventChannel,
    event: event as GatewayEventName,
    request_id: requestId,
    seq,
    data: payload,
    ts_ms: tsMs,
    terminal: Boolean(obj.terminal),
  };
}

export class WsChatClient {
  private readonly endpoint: string;
  private readonly reconnectDelayMs: number;
  private readonly handlers: WsChatClientOptions;
  private socket: WebSocket | null = null;
  private manualClose = false;
  private reconnectTimer: number | null = null;

  constructor(options: WsChatClientOptions) {
    this.endpoint = options.endpoint;
    this.reconnectDelayMs = options.reconnectDelayMs || 1200;
    this.handlers = options;
  }

  connect(): void {
    if (this.socket && (this.socket.readyState === WebSocket.OPEN || this.socket.readyState === WebSocket.CONNECTING)) {
      return;
    }
    this.manualClose = false;
    this.handlers.onStatus("connecting");

    const socket = new WebSocket(this.endpoint);
    this.socket = socket;

    socket.onopen = () => {
      if (this.socket !== socket) {
        return;
      }
      this.handlers.onStatus("online");
      this.handlers.onConnected();
    };

    socket.onmessage = (event: MessageEvent<string>) => {
      if (this.socket !== socket) {
        return;
      }
      const message = parseInboundMessage(event.data);
      if (!message) {
        this.handlers.onParseError("invalid ws payload");
        return;
      }
      this.handlers.onEvent(message);
    };

    socket.onclose = () => {
      if (this.socket !== socket) {
        return;
      }
      this.socket = null;
      this.handlers.onStatus("offline");
      this.handlers.onDisconnected();
      this.scheduleReconnect();
    };

    socket.onerror = () => {
      if (this.socket !== socket) {
        return;
      }
      this.handlers.onStatus("offline");
    };
  }

  disconnect(): void {
    this.manualClose = true;
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (!this.socket) {
      this.handlers.onStatus("offline");
      this.handlers.onDisconnected();
      return;
    }
    const socket = this.socket;
    this.socket = null;
    this.handlers.onStatus("offline");
    this.handlers.onDisconnected();
    socket.close();
  }

  sendUserMessage(payload: { requestId: string; text: string }): boolean {
    if (!this.socket || this.socket.readyState !== WebSocket.OPEN) {
      return false;
    }
    this.socket.send(
      JSON.stringify({
        type: "user_message",
        request_id: payload.requestId,
        text: payload.text,
      }),
    );
    return true;
  }

  private scheduleReconnect(): void {
    if (this.manualClose || this.reconnectTimer !== null) {
      return;
    }
    this.reconnectTimer = window.setTimeout(() => {
      this.reconnectTimer = null;
      this.connect();
    }, this.reconnectDelayMs);
  }
}
