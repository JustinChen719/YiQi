from __future__ import annotations

import json
from pydantic import ValidationError

from core.schemas.interface.websocket import (
    WsAckMessage,
    WsDoneMessage,
    WsErrorMessage,
    WsSystemMessage,
    WsDeltaMessage,
    WsUserMessage,
)


def parse_client_message(raw_text: str) -> tuple[WsUserMessage | None, str | None]:
    try:
        payload = json.loads(raw_text)
    except json.JSONDecodeError:
        return None, "Payload must be valid JSON"

    if not isinstance(payload, dict):
        return None, "Payload must be a JSON object"

    try:
        return WsUserMessage.model_validate(payload), None
    except ValidationError as e:
        return None, e.errors()[0]["msg"]


def ack_message(request_id: str) -> WsAckMessage:
    return WsAckMessage(request_id=request_id)


def delta_message(request_id: str, content: str) -> WsDeltaMessage:
    return WsDeltaMessage(request_id=request_id, content=content)


def done_message(request_id: str) -> WsDoneMessage:
    return WsDoneMessage(request_id=request_id)


def error_message(request_id: str | None, code: str, message: str) -> WsErrorMessage:
    return WsErrorMessage(request_id=request_id, code=code, message=message)


def system_message(event: str, detail: dict[str, object] | None = None) -> WsSystemMessage:
    return WsSystemMessage(event=event, detail=detail or {})
