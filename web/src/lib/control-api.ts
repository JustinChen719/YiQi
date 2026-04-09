import type { ControlCommandResult } from "./types";

const CONTROL_ENDPOINT = "/control/command";

export async function callControlCommand(command: string): Promise<ControlCommandResult> {
  const startedAt = performance.now();
  const response = await fetch(CONTROL_ENDPOINT, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command }),
  });
  const payload = (await response.json()) as { ok?: unknown; message?: unknown };
  return {
    ok: Boolean(payload.ok),
    message: String(payload.message || ""),
    elapsedMs: Math.round(performance.now() - startedAt),
  };
}
