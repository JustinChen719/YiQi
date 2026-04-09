import { LitElement, html } from "lit";
import { customElement, state } from "lit/decorators.js";

import "./app-sidebar";
import "./chat-workspace";
import "./overview-dashboard";
import "./stage-timeline";
import { callControlCommand } from "../lib/control-api";
import { parseStatusMessage } from "../lib/status-parser";
import { makeId, nowText } from "../lib/time";
import type { ChatEntry, LogEntry, OverviewMetric, StageEntry, ViewMode, WsClientStatus } from "../lib/types";
import { WsChatClient } from "../lib/ws-chat-client";
import type { ChatStage, ChatStageStatus, GatewayEvent } from "../generated/ws-protocol";

@customElement("yiqi-console-app")
export class YiqiConsoleApp extends LitElement {
  @state() private currentView: ViewMode = "chat";
  @state() private serviceEndpoint = "-";
  @state() private statusMessage = "-";
  @state() private statusUpdatedAt = "-";
  @state() private wsEndpoint = "-";
  @state() private wsStatus: WsClientStatus = "offline";
  @state() private wsConnectionId = "-";
  @state() private activeRequestId = "-";
  @state() private chatInput = "";
  @state() private logs: LogEntry[] = [];
  @state() private chats: ChatEntry[] = [];
  @state() private stageEntries: StageEntry[] = [];

  private readonly logLimit = 200;
  private readonly pendingAssistantByRequest = new Map<string, string>();
  private readonly stageOrder: ChatStage[] = [
    "context.prepare",
    "memory.extract",
    "memory.recall",
    "memory.curate",
    "memory.commit",
    "response.generate",
    "finalize",
  ];
  private readonly stageLabels: Record<ChatStage, string> = {
    "context.prepare": "Prepare Context",
    "memory.extract": "Extract Facts",
    "memory.recall": "Recall Memory",
    "memory.curate": "Curate Memory",
    "memory.commit": "Commit Memory",
    "response.generate": "Generate Reply",
    finalize: "Finalize Turn",
  };

  private wsClient: WsChatClient | null = null;

  protected createRenderRoot(): Element | ShadowRoot {
    return this;
  }

  connectedCallback(): void {
    super.connectedCallback();
    this.wsEndpoint = this.resolveWsEndpoint();
    void this.refreshServiceStatus();
    this.mountWsClient();
    this.wsClient?.connect();
  }

  disconnectedCallback(): void {
    this.wsClient?.disconnect();
    super.disconnectedCallback();
  }

  private get overviewMetrics(): OverviewMetric[] {
    return [
      {
        kicker: "Gateway",
        value: this.serviceEndpoint,
        detail: this.statusMessage,
      },
      {
        kicker: "WebSocket",
        value: this.wsEndpoint,
        detail: `Session ${this.wsConnectionId}`,
      },
      {
        kicker: "Active Request",
        value: this.activeRequestId,
        detail: `Updated ${this.statusUpdatedAt}`,
      },
      {
        kicker: "Conversation",
        value: `${this.chats.length} messages`,
        detail: `${this.logs.length} runtime events`,
      },
    ];
  }

  private mountWsClient(): void {
    this.wsClient = new WsChatClient({
      endpoint: this.wsEndpoint,
      onStatus: status => {
        this.wsStatus = status;
      },
      onConnected: () => {
        this.appendLog("ws:connect", true, `Connected ${this.wsEndpoint}`, 0);
      },
      onDisconnected: () => {
        this.wsConnectionId = "-";
      },
      onEvent: event => {
        this.handleGatewayEvent(event);
      },
      onParseError: message => {
        this.appendLog("ws:parse", false, message, 0);
      },
    });
  }

  private resolveWsEndpoint(): string {
    const customWs = import.meta.env.VITE_GATEWAY_WS_URL as string | undefined;
    if (customWs && customWs.trim()) {
      return customWs.trim();
    }
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    return `${protocol}://${window.location.host}/ws/chat`;
  }

  private appendLog(command: string, ok: boolean, message: string, elapsedMs: number): void {
    const entry: LogEntry = {
      id: makeId("log"),
      at: nowText(),
      command,
      ok,
      message,
      elapsedMs,
    };
    this.logs = [entry, ...this.logs].slice(0, this.logLimit);
  }

  private pushChat(role: ChatEntry["role"], content: string, requestId: string): string {
    const id = makeId("chat");
    const entry: ChatEntry = {
      id,
      role,
      content,
      requestId,
      at: nowText(),
    };
    this.chats = [...this.chats, entry];
    queueMicrotask(() => {
      const chatList = this.querySelector<HTMLElement>("#chatList");
      if (chatList) {
        chatList.scrollTop = chatList.scrollHeight;
      }
    });
    return id;
  }

  private updateChatContent(chatId: string, nextContent: string): void {
    this.chats = this.chats.map(item => (item.id === chatId ? { ...item, content: nextContent } : item));
  }

  private ensureAssistantEntry(requestId: string): string {
    const key = String(requestId || "").trim();
    if (!key) {
      return this.pushChat("assistant", "", "");
    }
    const existing = this.pendingAssistantByRequest.get(key);
    if (existing) {
      return existing;
    }
    const chatId = this.pushChat("assistant", "", key);
    this.pendingAssistantByRequest.set(key, chatId);
    return chatId;
  }

  private appendAssistantText(requestId: string, content: string): void {
    const text = String(content || "");
    if (!text) {
      return;
    }
    const chatId = this.ensureAssistantEntry(requestId);
    const current = this.chats.find(item => item.id === chatId);
    if (!current) {
      return;
    }
    this.updateChatContent(chatId, `${current.content}${text}`);
  }

  private appendAssistantError(requestId: string, message: string): void {
    const text = `Error: ${String(message || "Unknown error")}`;
    const key = String(requestId || "").trim();
    if (!key) {
      this.pushChat("assistant", text, "");
      return;
    }
    const chatId = this.ensureAssistantEntry(key);
    const current = this.chats.find(item => item.id === chatId);
    if (!current) {
      this.pushChat("assistant", text, key);
      return;
    }
    const next = current.content ? `${current.content}\n${text}` : text;
    this.updateChatContent(chatId, next);
  }

  private setActiveRequest(requestId: string): void {
    const nextRequestId = String(requestId || "").trim();
    if (!nextRequestId || this.activeRequestId === nextRequestId) {
      return;
    }
    this.activeRequestId = nextRequestId;
    this.stageEntries = [];
  }

  private upsertStageEntry(
    requestId: string,
    group: string,
    stage: ChatStage,
    status: ChatStageStatus,
    error?: string,
  ): void {
    if (!requestId) {
      return;
    }
    if (this.activeRequestId !== requestId) {
      this.activeRequestId = requestId;
      this.stageEntries = [];
    }

    const current = this.stageEntries.find(item => item.stage === stage);
    const nextEntry: StageEntry = {
      id: current?.id || makeId("stage"),
      requestId,
      group,
      stage,
      status,
      at: nowText(),
      error,
    };

    if (!current) {
      this.stageEntries = [...this.stageEntries, nextEntry];
      return;
    }

    this.stageEntries = this.stageEntries.map(item => (item.stage === stage ? nextEntry : item));
  }

  private handleGatewayEvent(event: GatewayEvent): void {
    const requestId = String(event.request_id || "");
    const data = event.data || {};

    if (event.event === "session.ready") {
      const sessionId = data.session_id;
      if (typeof sessionId === "string" && sessionId.trim()) {
        this.wsConnectionId = sessionId;
      }
      this.appendLog("ws:session", true, JSON.stringify(data), 0);
      return;
    }

    if (event.event === "chat.accepted") {
      if (requestId) {
        this.setActiveRequest(requestId);
      }
      const queueSize = data.queue_size;
      const queued = data.queued === true;
      const inputLength = data.input_length;
      if (typeof queueSize === "number") {
        this.appendLog("chat:accepted", true, `request=${requestId} queued=${queued} queue_size=${queueSize}`, 0);
        return;
      }
      if (typeof inputLength === "number") {
        this.appendLog("chat:start", true, `request=${requestId} input_length=${inputLength}`, 0);
        return;
      }
      this.appendLog("chat:accepted", true, JSON.stringify(data), 0);
      return;
    }

    if (event.event === "chat.status") {
      const group = typeof data.group === "string" ? data.group : "-";
      const stage = data.chat_stage;
      const status = data.chat_stage_status;
      const error = typeof data.error === "string" ? data.error : undefined;
      if (typeof stage === "string" && typeof status === "string") {
        this.upsertStageEntry(requestId, group, stage as ChatStage, status as ChatStageStatus, error);
      }
      this.appendLog("chat:status", status !== "failed", `[${group}] ${stage} -> ${status}${error ? ` error=${error}` : ""}`, 0);
      return;
    }

    if (event.event === "chat.delta") {
      const delta = typeof data.delta === "string" ? data.delta : typeof data.content === "string" ? data.content : "";
      this.appendAssistantText(requestId, delta);
      return;
    }

    if (event.event === "chat.done") {
      const responseContent =
        typeof data.response_content === "string"
          ? data.response_content
          : typeof data.final_content === "string"
            ? data.final_content
            : "";
      if (responseContent) {
        const chatId = this.ensureAssistantEntry(requestId);
        const current = this.chats.find(item => item.id === chatId);
        if (current && !current.content) {
          this.updateChatContent(chatId, responseContent);
        }
      }
      this.pendingAssistantByRequest.delete(requestId);
      this.appendLog("chat:done", true, `request=${requestId}`, 0);
      return;
    }

    if (event.event === "chat.aborted") {
      const message = typeof data.message === "string" ? data.message : "Request aborted";
      this.appendAssistantError(requestId, message);
      this.pendingAssistantByRequest.delete(requestId);
      this.appendLog("chat:aborted", false, `request=${requestId} ${message}`, 0);
      return;
    }

    if (event.event === "command.result") {
      const ok = data.ok === true;
      const message = typeof data.message === "string" ? data.message : JSON.stringify(data);
      this.appendLog("command", ok, message, 0);
      return;
    }

    if (event.event === "system.log") {
      this.appendLog("system", true, JSON.stringify(data), 0);
      return;
    }

    if (event.event === "error") {
      const message = typeof data.message === "string" ? data.message : "Unknown error";
      const code = typeof data.code === "string" ? ` code=${data.code}` : "";
      this.appendLog("error", false, `request=${requestId}${code} ${message}`.trim(), 0);
      return;
    }

    this.appendLog(`${event.type}:${event.event}`, true, JSON.stringify(data), 0);
  }

  private async refreshServiceStatus(): Promise<void> {
    try {
      const result = await callControlCommand("status");
      const parsed = parseStatusMessage(result.message);
      this.serviceEndpoint = parsed.httpUrl || window.location.origin;
      this.statusMessage = parsed.summary;
      this.statusUpdatedAt = nowText();
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      this.serviceEndpoint = window.location.origin;
      this.statusMessage = `Failed to fetch status: ${message}`;
      this.statusUpdatedAt = nowText();
      this.appendLog("status", false, message, 0);
    }
  }

  private sendChatMessage(content: string): void {
    const text = String(content || "").trim();
    if (!text) {
      return;
    }

    const requestId = makeId("req");
    const sent = this.wsClient?.sendUserMessage({ requestId, text }) || false;
    if (!sent) {
      this.appendLog("ws:send", false, "WebSocket is offline", 0);
      return;
    }

    this.setActiveRequest(requestId);
    this.pushChat("user", text, requestId);
  }

  private handleSwitchView(event: CustomEvent<ViewMode>): void {
    this.currentView = event.detail;
  }

  private handleChatInput(event: CustomEvent<string>): void {
    this.chatInput = event.detail;
  }

  private handleSendChat(): void {
    const text = this.chatInput;
    this.chatInput = "";
    this.sendChatMessage(text);
  }

  private handleConnectClick(): void {
    this.wsClient?.connect();
  }

  private handleDisconnectClick(): void {
    this.wsClient?.disconnect();
  }

  private handleRefreshClick(): void {
    void this.refreshServiceStatus();
  }

  private handleClearLogs(): void {
    this.logs = [];
  }

  render() {
    return html`
      <main class="app-shell ${this.wsStatus}">
        <app-sidebar
          .currentView=${this.currentView}
          .wsStatus=${this.wsStatus}
          .statusMessage=${this.statusMessage}
          @switch-view=${this.handleSwitchView}
          @refresh-status=${this.handleRefreshClick}
        ></app-sidebar>

        <section class="main-shell">
          ${this.currentView === "chat"
            ? html`
                <section class="content-view chat-view">
                  <chat-workspace
                    .wsStatus=${this.wsStatus}
                    .activeRequestId=${this.activeRequestId}
                    .serviceEndpoint=${this.serviceEndpoint}
                    .wsConnectionId=${this.wsConnectionId}
                    .chats=${this.chats}
                    .chatInput=${this.chatInput}
                    @connect-ws=${this.handleConnectClick}
                    @disconnect-ws=${this.handleDisconnectClick}
                    @chat-input=${this.handleChatInput}
                    @send-chat=${this.handleSendChat}
                  ></chat-workspace>
                  <aside class="side-panel">
                    <stage-timeline
                      .stageEntries=${this.stageEntries}
                      .stageOrder=${this.stageOrder}
                      .stageLabels=${this.stageLabels}
                    ></stage-timeline>
                  </aside>
                </section>
              `
            : html`
                <overview-dashboard
                  .metrics=${this.overviewMetrics}
                  .logs=${this.logs}
                  @clear-logs=${this.handleClearLogs}
                ></overview-dashboard>
              `}
        </section>
      </main>
    `;
  }
}
