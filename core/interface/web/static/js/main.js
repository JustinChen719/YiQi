import { callControlCommand } from "/static/js/control-api.js?v=20260329a";
import { createLogStore } from "/static/js/log-store.js?v=20260329a";
import {
  appendChat,
  appendLog,
  clearLogs,
  ensureChatBody,
  nowText,
  queryDom,
  renderStatus,
  setWsStatus,
} from "/static/js/dom-view.js?v=20260329a";
import { createWsChatClient } from "/static/js/ws-chat.js?v=20260329a";

const LOG_LIMIT = 200;
const WS_ENDPOINT = `${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/ws/chat`;

const dom = queryDom();
const logStore = createLogStore(LOG_LIMIT);
const pendingAssistantByRequest = new Map();

function makeRequestId() {
  if (window.crypto && typeof window.crypto.randomUUID === "function") {
    return window.crypto.randomUUID();
  }
  return `req-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

function appendControlLog(command, ok, message, elapsedMs) {
  const entry = {
    at: nowText(),
    command,
    elapsedMs,
    ok,
    message,
  };
  logStore.prepend(entry);
  appendLog(dom, entry, LOG_LIMIT);
}

function ensureAssistantEntry(requestId) {
  const key = String(requestId || "").trim();
  if (!key) {
    return {
      item: appendChat(dom, "assistant", "", ""),
      body: null,
    };
  }

  const existing = pendingAssistantByRequest.get(key);
  if (existing) {
    const existingBody = ensureChatBody(existing);
    if (existingBody) {
      return { item: existing, body: existingBody };
    }
  }

  const created = appendChat(dom, "assistant", "", key);
  pendingAssistantByRequest.set(key, created);
  return {
    item: created,
    body: ensureChatBody(created),
  };
}

function appendAssistantText(requestId, content) {
  const text = String(content || "");
  if (!text) {
    return;
  }

  const entry = ensureAssistantEntry(requestId);
  const body = entry.body || ensureChatBody(entry.item);
  if (!body) {
    appendControlLog("ws:render", false, "助手消息容器不存在", 0);
    return;
  }

  body.textContent += text;
  dom.chatListEl.scrollTop = dom.chatListEl.scrollHeight;
}

function appendAssistantError(requestId, message) {
  const text = `错误：${String(message || "未知错误")}`;
  const key = String(requestId || "").trim();
  if (!key) {
    appendChat(dom, "assistant", text, "");
    return;
  }

  const entry = ensureAssistantEntry(key);
  const body = entry.body || ensureChatBody(entry.item);
  if (!body) {
    appendChat(dom, "assistant", text, key);
    return;
  }

  body.textContent = body.textContent ? `${body.textContent}\n${text}` : text;
  dom.chatListEl.scrollTop = dom.chatListEl.scrollHeight;
}

function clearPendingAssistant(requestId) {
  const key = String(requestId || "").trim();
  if (key) {
    pendingAssistantByRequest.delete(key);
  }
}

async function refreshServiceStatus() {
  try {
    const result = await callControlCommand("status");
    renderStatus(dom, result.message);
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    renderStatus(dom, `状态获取失败：${message}`);
    appendControlLog("status", false, `网络错误：${message}`, 0);
  }
}

function sendChatMessage(content) {
  const text = String(content || "").trim();
  if (!text) {
    return;
  }

  const requestId = makeRequestId();
  const sent = wsClient.sendUserMessage({ requestId, text });
  if (!sent) {
    appendControlLog("ws:send", false, "WebSocket 未连接", 0);
    return;
  }

  appendChat(dom, "user", text, requestId);
}

function handleSystemMessage(msg) {
  const eventName = String(msg && msg.event ? msg.event : "");
  const detail = msg && msg.detail ? msg.detail : {};

  if (eventName === "connected" && detail.session_id) {
    dom.wsConnectionIdEl.textContent = String(detail.session_id);
    appendControlLog("ws:connected", true, JSON.stringify(detail), 0);
    return;
  }

  if (eventName === "queued") {
    appendControlLog("ws:queued", true, JSON.stringify(detail), 0);
    return;
  }

  if (eventName === "processing") {
    appendControlLog("ws:processing", true, JSON.stringify(detail), 0);
    return;
  }

  if (eventName === "gateway" && detail.request_id && detail.message) {
    appendAssistantText(String(detail.request_id), String(detail.message));
    appendControlLog("ws:gateway", true, JSON.stringify(detail), 0);
    return;
  }

  appendControlLog(`ws:${eventName || "system"}`, true, JSON.stringify(detail), 0);
}

const wsClient = createWsChatClient({
  endpoint: WS_ENDPOINT,
  onAck(msg) {
    if (msg && msg.request_id) {
      appendControlLog("ws:ack", true, `请求已接收：${String(msg.request_id)}`, 0);
    }
  },
  onStatus(state) {
    setWsStatus(dom, state);
  },
  onConnected() {
    appendControlLog("ws:connect", true, `已连接：${WS_ENDPOINT}`, 0);
  },
  onDisconnected() {
    dom.wsConnectionIdEl.textContent = "-";
  },
  onSystem(msg) {
    handleSystemMessage(msg);
  },
  onDelta(msg) {
    appendAssistantText(String(msg && msg.request_id ? msg.request_id : ""), String(msg && msg.content ? msg.content : ""));
  },
  onDone(msg) {
    clearPendingAssistant(String(msg && msg.request_id ? msg.request_id : ""));
  },
  onError(msg) {
    const requestId = String(msg && msg.request_id ? msg.request_id : "");
    const message = String(msg && msg.message ? msg.message : "未知错误");
    appendAssistantError(requestId, message);
    clearPendingAssistant(requestId);
    appendControlLog("ws:error", false, message, 0);
  },
});

function bindEvents() {
  dom.clearLogBtnEl.addEventListener("click", () => {
    logStore.clear();
    clearLogs(dom);
  });

  dom.wsConnectBtnEl.addEventListener("click", () => {
    wsClient.connect();
  });

  dom.wsDisconnectBtnEl.addEventListener("click", () => {
    wsClient.disconnect();
  });

  dom.chatFormEl.addEventListener("submit", event => {
    event.preventDefault();
    const text = dom.chatInputEl.value;
    dom.chatInputEl.value = "";
    sendChatMessage(text);
  });
}

function start() {
  renderStatus(dom, "加载中...");
  setWsStatus(dom, "offline");
  dom.wsEndpointEl.textContent = WS_ENDPOINT;
  bindEvents();
  refreshServiceStatus();
  wsClient.connect();
}

start();
