import { LitElement, html } from "lit";
import { customElement, property } from "lit/decorators.js";

import type { StageEntry } from "../lib/types";
import type { ChatStage, ChatStageStatus } from "../generated/ws-protocol";

@customElement("stage-timeline")
export class StageTimeline extends LitElement {
  @property({ attribute: false }) stageEntries: StageEntry[] = [];
  @property({ attribute: false }) stageOrder: ChatStage[] = [];
  @property({ attribute: false }) stageLabels: Record<ChatStage, string> = {} as Record<ChatStage, string>;

  protected createRenderRoot(): Element | ShadowRoot {
    return this;
  }

  private statusLabel(status?: ChatStageStatus): string {
    if (!status) {
      return "Idle";
    }
    return status.charAt(0).toUpperCase() + status.slice(1);
  }

  private statusTone(status?: ChatStageStatus): string {
    return status || "idle";
  }

  render() {
    return html`
      <section class="panel stage-panel">
        <div class="panel-title">
          <p class="panel-kicker">Pipeline</p>
          <h2>Execution Timeline</h2>
        </div>
        <p class="panel-note">Stages for the active request are tracked here in real time.</p>
        <ul class="stage-list">
          ${this.stageOrder.map(stage => {
            const entry = this.stageEntries.find(item => item.stage === stage);
            return html`
              <li class="stage-item ${this.statusTone(entry?.status)}">
                <div class="stage-marker"></div>
                <div class="stage-copy">
                  <div class="stage-row">
                    <strong>${this.stageLabels[stage]}</strong>
                    <span class="stage-badge ${this.statusTone(entry?.status)}">${this.statusLabel(entry?.status)}</span>
                  </div>
                  <p>${entry?.group ? `${entry.group} pipeline` : "Waiting for execution"}</p>
                  <p class="stage-meta">${entry?.error || entry?.at || "No activity yet"}</p>
                </div>
              </li>
            `;
          })}
        </ul>
      </section>
    `;
  }
}
