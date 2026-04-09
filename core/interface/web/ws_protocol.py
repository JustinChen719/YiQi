from __future__ import annotations

import json

from pydantic import ValidationError

from core.schemas.interface.gateway import GatewayEvent, GatewayEventChannel, GatewayEventName
from core.schemas.interface.websocket import WsUserMessage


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


def build_ws_event(
    *,
    channel: GatewayEventChannel,
    event: GatewayEventName,
    request_id: str | None,
    turn_id: str | None,
    seq: int,
    ts_ms: int,
    terminal: bool = False,
    data: dict[str, object] | None = None,
) -> GatewayEvent:
    return GatewayEvent(
        type=channel,
        event=event,
        request_id=request_id,
        turn_id=turn_id,
        seq=seq,
        ts_ms=ts_ms,
        terminal=terminal,
        data=data or {},
    )
