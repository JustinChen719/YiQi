export function queryDom() {
  return {
    serviceEndpointEl: document.getElementById("serviceEndpoint"),
    statusMessageEl: document.getElementById("statusMessage"),
    statusUpdatedAtEl: document.getElementById("statusUpdatedAt"),
    logListEl: document.getElementById("logList"),
    clearLogBtnEl: document.getElementById("clearLogBtn"),
    wsStatusBadgeEl: document.getElementById("wsStatusBadge"),
    wsEndpointEl: document.getElementById("wsEndpoint"),
    wsConnectionIdEl: document.getElementById("wsConnectionId"),
    wsConnectBtnEl: document.getElementById("wsConnectBtn"),
    wsDisconnectBtnEl: document.getElementById("wsDisconnectBtn"),
    chatListEl: document.getElementById("chatList"),
    chatFormEl: document.getElementById("chatForm"),
    chatInputEl: document.getElementById("chatInput"),
    chatSendBtnEl: document.getElementById("chatSendBtn"),
  };
}

export function nowText() {
  return new Date().toLocaleString("zh-CN", { hour12: false });
}

export function setWsStatus(dom, state) {
  const labelMap = {
    offline: "离线",
    connecting: "连接中",
    online: "在线",
  };
  dom.wsStatusBadgeEl.textContent = labelMap[state] || state;
  dom.wsStatusBadgeEl.className = `badge ${state}`;
}

export function renderStatus(dom, message) {
  const parsed = parseStatusMessage(message);
  dom.serviceEndpointEl.textContent = parsed.httpUrl || window.location.origin;
  dom.statusMessageEl.textContent = parsed.summary;
  dom.statusUpdatedAtEl.textContent = nowText();
}

export function appendLog(dom, entry, maxEntries) {
  const item = document.createElement("li");
  item.className = "log-item";
  if (!entry.ok) {
    item.classList.add("error");
  }

  const title = document.createElement("div");
  title.className = "log-item-title";
  title.textContent = `[${entry.at}] ${entry.command} (${entry.elapsedMs}ms)`;
  item.appendChild(title);

  const message = document.createElement("pre");
  message.className = "log-item-message";
  message.textContent = `${entry.ok ? "成功" : "错误"}：${entry.message}`;
  item.appendChild(message);

  dom.logListEl.prepend(item);
  while (dom.logListEl.children.length > maxEntries) {
    dom.logListEl.removeChild(dom.logListEl.lastElementChild);
  }
}

export function clearLogs(dom) {
  dom.logListEl.textContent = "";
}

export function appendChat(dom, role, content, requestId) {
  const item = document.createElement("li");
  item.className = `chat-item ${role}`;
  if (requestId) {
    item.dataset.requestId = requestId;
  }

  const bubble = document.createElement("article");
  bubble.className = "chat-bubble";

  const meta = document.createElement("div");
  meta.className = "chat-meta";
  meta.textContent = `${roleLabel(role)} · ${nowText()}`;
  bubble.appendChild(meta);

  const body = document.createElement("pre");
  body.className = "chat-body";
  body.textContent = content || "";
  bubble.appendChild(body);

  item.appendChild(bubble);

  dom.chatListEl.appendChild(item);
  dom.chatListEl.scrollTop = dom.chatListEl.scrollHeight;
  return item;
}

export function ensureChatBody(item) {
  if (!item) {
    return null;
  }
  let body = item.querySelector(".chat-body");
  if (body) {
    return body;
  }
  const bubble = item.querySelector(".chat-bubble") || item;
  body = document.createElement("pre");
  body.className = "chat-body";
  bubble.appendChild(body);
  return body;
}

function roleLabel(role) {
  if (role === "user") {
    return "你";
  }
  if (role === "assistant") {
    return "YiQi";
  }
  return role || "消息";
}

function parseStatusMessage(message) {
  const text = String(message || "").trim();
  if (!text) {
    return { httpUrl: "", summary: "-" };
  }

  const detailMap = {};
  for (const line of text.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed.startsWith("-")) {
      continue;
    }
    const content = trimmed.slice(1).trim();
    const separatorIndex = content.indexOf(":");
    if (separatorIndex <= 0) {
      continue;
    }
    const key = content.slice(0, separatorIndex).trim();
    const value = content.slice(separatorIndex + 1).trim();
    detailMap[key] = value;
  }

  const httpUrl = detailMap.http_url || "";
  const statusLabel = detailMap.process_running === "True" ? "运行中" : "未运行";
  const portLabel = detailMap.port ? `端口 ${detailMap.port}` : "";
  const uptimeLabel = detailMap.uptime ? `已运行 ${detailMap.uptime}` : "";
  const pidLabel = detailMap.pid ? `PID ${detailMap.pid}` : "";
  const summaryParts = [statusLabel, portLabel, uptimeLabel, pidLabel].filter(Boolean);

  return {
    httpUrl,
    summary: summaryParts.length > 0 ? summaryParts.join(" · ") : text,
  };
}
