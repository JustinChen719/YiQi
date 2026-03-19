export const CONTROL_ENDPOINT = "/control/command";

export async function callControlCommand(command) {
  const startedAt = performance.now();
  const response = await fetch(CONTROL_ENDPOINT, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command: command }),
  });
  const payload = await response.json();
  return {
    ok: Boolean(payload.ok),
    message: String(payload.message || ""),
    elapsedMs: Math.round(performance.now() - startedAt),
  };
}
