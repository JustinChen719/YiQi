import { callControlCommand } from "/static/js/control-api.js";
import { createLogStore } from "/static/js/log-store.js";
import {
  appendChat,
  appendLog,
  clearLogs,
  nowText,
  queryDom,
  renderStatus,
  setBusy,
  setWsStatus,
} from "/static/js/dom-view.js";
import { createWsChatClient } from "/static/js/ws-chat.js";

const LOG_LIMIT = 200;
const WS_ENDPOINT = `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/ws/chat`;

const dom = queryDom();
const logStore = createLogStore(LOG_LIMIT);
const pendingAssistantByRequest = new Map();
let wsConnectionId = "";

function makeRequestId() {
  if (window.crypto && typeof window.crypto.randomUUID === "function") {
    return window.crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

function writeLog(entry) {
  logStore.prepend(entry);
  appendLog(dom, entry, LOG_LIMIT);
}

function appendControlLog(command, ok, message, elapsedMs) {
  writeLog({
    at: nowText(),
    command: command,
    elapsedMs: elapsedMs,
    ok: ok,
    message: message,
  });
}

function updateAssistantDelta(requestId, delta) {
  const target = pendingAssistantByRequest.get(requestId);
  if (!target) {
    const created = appendChat(dom, "assistant", delta, requestId);
    pendingAssistantByRequest.set(requestId, created);
    return;
  }
  const body = target.querySelector(".chat-body");
  body.textContent += delta;
  dom.chatListEl.scrollTop = dom.chatListEl.scrollHeight;
}

function markAssistantDone(requestId) {
  pendingAssistantByRequest.delete(requestId);
}

async function sendCommand(command, opts) {
  const options = opts || {};
  const trimmed = (command || "").trim();
  if (!trimmed) {
    appendControlLog("(empty)", false, "Command is empty", 0);
    return;
  }

  setBusy(dom, true);
  try {
    const result = await callControlCommand(trimmed);
    appendControlLog(trimmed, result.ok, result.message, result.elapsedMs);

    if (trimmed === "status") {
      renderStatus(dom, result.message);
    }
    if (options.refreshStatus !== false && trimmed !== "status" && trimmed !== "stop") {
      await sendCommand("status", { refreshStatus: false });
    }
  } catch (error) {
    appendControlLog(trimmed, false, `Network error: ${error instanceof Error ? error.message : String(error)}`, 0);
  } finally {
    setBusy(dom, false);
  }
}

function connectWs() {
  wsClient.connect();
}

function disconnectWs() {
  wsClient.disconnect();
}

function sendChatMessage(content) {
  const text = (content || "").trim();
  if (!text) {
    return;
  }
  const requestId = makeRequestId();
  const sent = wsClient.sendUserMessage({ requestId: requestId, text: text });
  if (!sent) {
    appendControlLog("ws_send", false, "websocket is not connected", 0);
    return;
  }
  appendChat(dom, "user", text, requestId);
}

const wsClient = createWsChatClient({
  endpoint: WS_ENDPOINT,
  onStatus(state) {
    setWsStatus(dom, state);
  },
  onConnected() {
    appendControlLog("ws_connect", true, `connected: ${WS_ENDPOINT}`, 0);
  },
  onDisconnected() {
    wsConnectionId = "";
    dom.wsConnectionIdEl.textContent = "-";
  },
  onSystem(msg) {
    const eventName = String(msg.event || "");
    if (eventName === "connected" && msg.detail && msg.detail.session_id) {
      wsConnectionId = String(msg.detail.session_id);
      dom.wsConnectionIdEl.textContent = wsConnectionId;
    }
    appendControlLog(`ws:${eventName || "system"}`, true, JSON.stringify(msg.detail || {}), 0);
  },
  onDelta(msg) {
    const requestId = msg.request_id ? String(msg.request_id) : "";
    updateAssistantDelta(requestId, String(msg.content || ""));
  },
  onDone(msg) {
    const requestId = msg.request_id ? String(msg.request_id) : "";
    markAssistantDone(requestId);
  },
  onError(msg) {
    const requestId = msg.request_id ? String(msg.request_id) : "";
    const message = String(msg.message || "unknown error");
    appendChat(dom, "assistant", `ERROR: ${message}`, requestId);
    markAssistantDone(requestId);
    appendControlLog("ws:error", false, message, 0);
  },
});

function bindEvents() {
  dom.commandButtons.forEach((button) => {
    button.addEventListener("click", async () => {
      await sendCommand(button.dataset.command || "");
    });
  });

  dom.customFormEl.addEventListener("submit", async (event) => {
    event.preventDefault();
    const command = dom.customInputEl.value.trim();
    dom.customInputEl.value = "";
    await sendCommand(command);
  });

  dom.clearLogBtnEl.addEventListener("click", () => {
    logStore.clear();
    clearLogs(dom);
  });

  dom.wsConnectBtnEl.addEventListener("click", () => {
    connectWs();
  });

  dom.wsDisconnectBtnEl.addEventListener("click", () => {
    disconnectWs();
  });

  dom.chatFormEl.addEventListener("submit", (event) => {
    event.preventDefault();
    const text = dom.chatInputEl.value;
    dom.chatInputEl.value = "";
    sendChatMessage(text);
  });
}

function start() {
  renderStatus(dom, "-");
  setWsStatus(dom, "offline");
  dom.wsEndpointEl.textContent = WS_ENDPOINT;
  bindEvents();
  sendCommand("status");
  connectWs();
}

start();
