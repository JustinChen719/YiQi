import { LitElement, html } from "lit";
import { customElement, property } from "lit/decorators.js";

import type { ViewMode, WsClientStatus } from "../lib/types";

@customElement("app-sidebar")
export class AppSidebar extends LitElement {
  @property({ type: String }) currentView: ViewMode = "chat";
  @property({ type: String }) wsStatus: WsClientStatus = "offline";
  @property({ type: String }) statusMessage = "-";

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

  private emitSwitchView(view: ViewMode): void {
    this.dispatchEvent(new CustomEvent<ViewMode>("switch-view", { detail: view, bubbles: true, composed: true }));
  }

  private emitRefresh(): void {
    this.dispatchEvent(new CustomEvent("refresh-status", { bubbles: true, composed: true }));
  }

  render() {
    return html`
      <aside class="nav-shell panel">
        <div class="brand-block nav-brand">
          <div class="brand-mark">YQ</div>
          <div>
            <p class="panel-kicker">YiQi</p>
            <h1>Console</h1>
          </div>
        </div>

        <nav class="nav-menu">
          <button class="nav-item ${this.currentView === "chat" ? "active" : ""}" @click=${() => this.emitSwitchView("chat")}>
            Chat
          </button>
          <button class="nav-item ${this.currentView === "overview" ? "active" : ""}" @click=${() => this.emitSwitchView("overview")}>
            Overview
          </button>
        </nav>

        <section class="nav-status">
          <div class="connection-card ${this.wsStatus}">
            <span class="connection-label">Connection State</span>
            <span class="connection-value">${this.statusLabel()}</span>
          </div>
          <p>${this.statusMessage}</p>
          <button class="ghost" @click=${this.emitRefresh}>Refresh</button>
        </section>
      </aside>
    `;
  }
}
