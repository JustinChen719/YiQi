export function queryDom() {
  return {
    serviceEndpointEl: document.getElementById("serviceEndpoint"),
    statusMessageEl: document.getElementById("statusMessage"),
    statusUpdatedAtEl: document.getElementById("statusUpdatedAt"),
    logListEl: document.getElementById("logList"),
    customFormEl: document.getElementById("customCommandForm"),
    customInputEl: document.getElementById("customCommandInput"),
    sendCustomCommandBtnEl: document.getElementById("sendCustomCommandBtn"),
    clearLogBtnEl: document.getElementById("clearLogBtn"),
    commandButtons: Array.from(document.querySelectorAll("button[data-command]")),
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
  return new Date().toLocaleString();
}

export function setBusy(dom, isBusy) {
  dom.commandButtons.forEach((button) => {
    button.disabled = isBusy;
  });
  dom.customInputEl.disabled = isBusy;
  dom.sendCustomCommandBtnEl.disabled = isBusy;
}

export function setWsStatus(dom, state) {
  dom.wsStatusBadgeEl.textContent = state;
  dom.wsStatusBadgeEl.className = `badge ${state}`;
}

export function renderStatus(dom, message) {
  dom.serviceEndpointEl.textContent = window.location.origin;
  dom.statusMessageEl.textContent = message || "-";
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
  message.textContent = `${entry.ok ? "OK" : "ERROR"}: ${entry.message}`;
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

  const meta = document.createElement("div");
  meta.className = "chat-meta";
  meta.textContent = `${role} · ${nowText()}`;
  item.appendChild(meta);

  const body = document.createElement("pre");
  body.className = "chat-body";
  body.textContent = content || "";
  item.appendChild(body);

  dom.chatListEl.appendChild(item);
  dom.chatListEl.scrollTop = dom.chatListEl.scrollHeight;
  return item;
}
