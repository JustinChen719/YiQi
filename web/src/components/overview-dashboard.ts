import { LitElement, html } from "lit";
import { customElement, property } from "lit/decorators.js";

import type { LogEntry, OverviewMetric } from "../lib/types";

@customElement("overview-dashboard")
export class OverviewDashboard extends LitElement {
  @property({ attribute: false }) metrics: OverviewMetric[] = [];
  @property({ attribute: false }) logs: LogEntry[] = [];

  protected createRenderRoot(): Element | ShadowRoot {
    return this;
  }

  private emitClearLogs(): void {
    this.dispatchEvent(new CustomEvent("clear-logs", { bubbles: true, composed: true }));
  }

  render() {
    return html`
      <section class="content-view overview-view">
        <section class="overview-grid">
          ${this.metrics.map(
            metric => html`
              <article class="metric-card panel">
                <p class="panel-kicker">${metric.kicker}</p>
                <h2>${metric.value}</h2>
                <p>${metric.detail}</p>
              </article>
            `,
          )}
        </section>

        <section class="panel log-panel">
          <div class="panel-title row">
            <div>
              <p class="panel-kicker">Runtime</p>
              <h2>Event Feed</h2>
            </div>
            <button class="ghost" @click=${this.emitClearLogs}>Clear</button>
          </div>
          <ul class="log-list">
            ${this.logs.map(
              entry => html`
                <li class="log-item ${entry.ok ? "ok" : "error"}">
                  <p class="log-item-title">${entry.command} · ${entry.at}</p>
                  <pre class="log-item-body">${entry.message}</pre>
                </li>
              `,
            )}
          </ul>
        </section>
      </section>
    `;
  }
}
