import type { ParsedStatus } from "./types";

export function parseStatusMessage(message: string): ParsedStatus {
  const text = String(message || "").trim();
  if (!text) {
    return { httpUrl: "", summary: "-" };
  }

  const detailMap: Record<string, string> = {};
  for (const line of text.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed.startsWith("-")) {
      continue;
    }
    const content = trimmed.slice(1).trim();
    const separator = content.indexOf(":");
    if (separator <= 0) {
      continue;
    }
    const key = content.slice(0, separator).trim();
    const value = content.slice(separator + 1).trim();
    detailMap[key] = value;
  }

  const httpUrl = detailMap.http_url || "";
  const statusLabel = detailMap.process_running === "True" ? "Running" : "Stopped";
  const portLabel = detailMap.port ? `Port ${detailMap.port}` : "";
  const uptimeLabel = detailMap.uptime ? `Uptime ${detailMap.uptime}` : "";
  const pidLabel = detailMap.pid ? `PID ${detailMap.pid}` : "";
  const summary = [statusLabel, portLabel, uptimeLabel, pidLabel].filter(Boolean).join(" · ");
  return {
    httpUrl,
    summary: summary || text,
  };
}
