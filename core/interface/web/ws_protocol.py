from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class WsUserMessage:
    request_id: str
    text: str


def parse_client_message(raw_text: str) -> tuple[WsUserMessage | None, str | None]:
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        return None, "Payload must be valid JSON"

    if not isinstance(payload, dict):
        return None, "Payload must be a JSON object"

    message_type = payload.get("type")
    if message_type != "user_message":
        return None, "Unsupported message type"

    request_id = payload.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        return None, "request_id must be a non-empty string"

    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        return None, "text must be a non-empty string"

    return WsUserMessage(request_id=request_id.strip(), text=text), None


def ack_message(request_id: str) -> dict[str, Any]:
    return {"type": "ack", "request_id": request_id}


def delta_message(request_id: str, content: str) -> dict[str, Any]:
    return {"type": "delta", "request_id": request_id, "content": content}


def done_message(request_id: str) -> dict[str, Any]:
    return {"type": "done", "request_id": request_id}


def error_message(request_id: str | None, code: str, message: str) -> dict[str, Any]:
    payload: dict[str, Any] = {"type": "error", "code": code, "message": message}
    if request_id:
        payload["request_id"] = request_id
    return payload


def system_message(event: str, detail: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"type": "system", "event": event, "detail": detail or {}}
