import { LitElement, html } from "lit";
import { customElement, property } from "lit/decorators.js";

import type { ChatEntry, WsClientStatus } from "../lib/types";

@customElement("chat-workspace")
export class ChatWorkspace extends LitElement {
  @property({ type: String }) wsStatus: WsClientStatus = "offline";
  @property({ type: String }) activeRequestId = "-";
  @property({ type: String }) serviceEndpoint = "-";
  @property({ type: String }) wsConnectionId = "-";
  @property({ attribute: false }) chats: ChatEntry[] = [];
  @property({ type: String }) chatInput = "";

  protected createRenderRoot(): Element | ShadowRoot {
    return this;
  }

  private statusLabel(): string {
    if (this.wsStatus === "online") {
      return "Online";
    }
    if (this.wsStatus === "connecting") {
      return "Connecting";
    }
    return "Offline";
  }

  private roleLabel(role: ChatEntry["role"]): string {
    return role === "user" ? "User" : "YiQi";
  }

  private roleAccent(role: ChatEntry["role"]): string {
    return role === "user" ? "U" : "Y";
  }

  private emitConnect(): void {
    this.dispatchEvent(new CustomEvent("connect-ws", { bubbles: true, composed: true }));
  }

  private emitDisconnect(): void {
    this.dispatchEvent(new CustomEvent("disconnect-ws", { bubbles: true, composed: true }));
  }

  private emitInput(event: Event): void {
    const target = event.target as HTMLInputElement;
    this.dispatchEvent(new CustomEvent<string>("chat-input", { detail: target.value, bubbles: true, composed: true }));
  }

  private emitSend(event: SubmitEvent): void {
    event.preventDefault();
    this.dispatchEvent(new CustomEvent("send-chat", { bubbles: true, composed: true }));
  }

  render() {
    return html`
      <section class="panel chat-panel">
        <div class="chat-head">
          <div class="panel-title">
            <p class="panel-kicker">Conversation</p>
            <h2>Realtime Workspace</h2>
          </div>
          <div class="head-meta">
            <span class="status-pill ${this.wsStatus}">${this.statusLabel()}</span>
            <span class="request-pill">Request ${this.activeRequestId}</span>
          </div>
        </div>

        <div class="chat-toolbar">
          <div class="toolbar-card">
            <span class="toolbar-label">Gateway</span>
            <strong>${this.serviceEndpoint}</strong>
          </div>
          <div class="toolbar-card">
            <span class="toolbar-label">Connection</span>
            <strong>${this.wsConnectionId}</strong>
          </div>
          <div class="toolbar-actions">
            <button @click=${this.emitConnect}>Connect</button>
            <button class="ghost" @click=${this.emitDisconnect}>Disconnect</button>
          </div>
        </div>

        <div class="chat-scroll">
          <ul id="chatList" class="chat-list">
            ${this.chats.length
              ? this.chats.map(
                  item => html`
                    <li class="chat-item ${item.role}">
                      <span class="chat-avatar ${item.role}">${this.roleAccent(item.role)}</span>
                      <article class="chat-bubble">
                        <p class="chat-meta">
                          <span>${this.roleLabel(item.role)}</span>
                          <span>${item.at}</span>
                          <span>${item.requestId || "-"}</span>
                        </p>
                        <pre class="chat-content">${item.content}</pre>
                      </article>
                    </li>
                  `,
                )
              : html`
                  <li class="empty-state">
                    <div class="empty-illustration">✦</div>
                    <h3>Start a new conversation</h3>
                    <p>Messages and stage updates will appear here after the first request is sent.</p>
                  </li>
                `}
          </ul>
        </div>

        <form class="chat-form" @submit=${this.emitSend}>
          <label for="chatInput">Message</label>
          <div class="chat-form-row">
            <input
              id="chatInput"
              name="chatInput"
              type="text"
              .value=${this.chatInput}
              @input=${this.emitInput}
              placeholder="Send a message to /ws/chat"
              autocomplete="off"
            />
            <button type="submit">Send</button>
          </div>
          <p class="composer-note">The conversation area scrolls as a whole, while each message is stacked from top to bottom.</p>
        </form>
      </section>
    `;
  }
}
