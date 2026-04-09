import type { ChatStage, ChatStageStatus } from "../generated/ws-protocol";

export type WsClientStatus = "offline" | "connecting" | "online";
export type ViewMode = "chat" | "overview";

export type ChatRole = "user" | "assistant";

export interface ChatEntry {
  id: string;
  role: ChatRole;
  content: string;
  requestId: string;
  at: string;
}

export interface LogEntry {
  id: string;
  at: string;
  command: string;
  ok: boolean;
  message: string;
  elapsedMs: number;
}

export interface StageEntry {
  id: string;
  requestId: string;
  group: string;
  stage: ChatStage;
  status: ChatStageStatus;
  at: string;
  error?: string;
}

export interface OverviewMetric {
  kicker: string;
  value: string;
  detail: string;
}

export interface ControlCommandResult {
  ok: boolean;
  message: string;
  elapsedMs: number;
}

export interface ParsedStatus {
  httpUrl: string;
  summary: string;
}
