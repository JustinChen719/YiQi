export function createWsChatClient(options) {
  const endpoint = options.endpoint;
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
    ws = new WebSocket(endpoint);

    ws.onopen = () => {
      onStatus("online");
      onConnected();
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        const msgType = String(msg.type || "");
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
      } catch (error) {
        onError({ message: `invalid ws payload: ${String(error)}` });
      }
    };

    ws.onclose = () => {
      ws = null;
      onStatus("offline");
      onDisconnected();
      scheduleReconnect();
    };

    ws.onerror = () => {
      onStatus("offline");
    };
  }

  function disconnect() {
    manualClose = true;
    if (reconnectTimer) {
      window.clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (ws) {
      ws.close();
      ws = null;
    }
    onStatus("offline");
    onDisconnected();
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
