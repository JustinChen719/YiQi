export function createWsChatClient(options) {
  const endpoint = options.endpoint;
  const onAck = options.onAck || (() => {});
  const onStatus = options.onStatus;
  const onConnected = options.onConnected;
  const onDisconnected = options.onDisconnected;
  const onSystem = options.onSystem;
  const onDelta = options.onDelta;
  const onDone = options.onDone;
  const onError = options.onError;

  let ws = null;
  let manualClose = false;
  let reconnectTimer = null;

  function scheduleReconnect() {
    if (manualClose || reconnectTimer) {
      return;
    }
    reconnectTimer = window.setTimeout(() => {
      reconnectTimer = null;
      connect();
    }, 1200);
  }

  function connect() {
    if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
      return;
    }
    manualClose = false;
    onStatus("connecting");
    const socket = new WebSocket(endpoint);
    ws = socket;

    socket.onopen = () => {
      if (ws !== socket) {
        return;
      }
      onStatus("online");
      onConnected();
    };

    socket.onmessage = (event) => {
      if (ws !== socket) {
        return;
      }
      let msg = null;
      try {
        msg = JSON.parse(event.data);
      } catch (error) {
        onError({ message: `invalid ws payload: ${String(error)}` });
        return;
      }

      try {
        const msgType = String(msg && msg.type ? msg.type : "");
        if (msgType === "ack") {
          onAck(msg);
          return;
        }
        if (msgType === "system") {
          onSystem(msg);
          return;
        }
        if (msgType === "delta") {
          onDelta(msg);
          return;
        }
        if (msgType === "done") {
          onDone(msg);
          return;
        }
        if (msgType === "error") {
          onError(msg);
          return;
        }
        onError({
          request_id: msg && msg.request_id ? msg.request_id : "",
          message: `unsupported ws payload type: ${msgType || "(empty)"}`,
        });
      } catch (error) {
        onError({
          request_id: msg && msg.request_id ? msg.request_id : "",
          message: `ws handler failed: ${String(error)}`,
        });
      }
    };

    socket.onclose = () => {
      if (ws !== socket) {
        return;
      }
      ws = null;
      onStatus("offline");
      onDisconnected();
      scheduleReconnect();
    };

    socket.onerror = () => {
      if (ws !== socket) {
        return;
      }
      onStatus("offline");
    };
  }

  function disconnect() {
    manualClose = true;
    if (reconnectTimer) {
      window.clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (!ws) {
      onStatus("offline");
      onDisconnected();
      return;
    }
    const socket = ws;
    ws = null;
    onStatus("offline");
    onDisconnected();
    socket.close();
  }

  function sendUserMessage(payload) {
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      return false;
    }
    ws.send(
      JSON.stringify({
        type: "user_message",
        request_id: payload.requestId,
        text: payload.text,
      })
    );
    return true;
  }

  return {
    connect,
    disconnect,
    sendUserMessage,
  };
}
