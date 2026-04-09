from core.schemas.interface.gateway import (
    ChatStage,
    ChatStageStatus,
    GatewayEvent,
    GatewayEventChannel,
    GatewayEventName,
)


class EventBuilder:
    def __init__(self) -> None:
        self._seq: int = 0
        self._request_id: str | None = None

    def build(
        self,
        *,
        channel: GatewayEventChannel,
        event: GatewayEventName,
        data: dict[str, object] | None = None,
        terminal: bool = False,
    ) -> GatewayEvent:
        self._seq += 1
        return GatewayEvent(
            type=channel,
            event=event,
            request_id=self._request_id,
            seq=self._seq,
            data=dict(data or {}),
            terminal=terminal,
        )

    def build_chat_stage(
        self,
        *,
        chat_stage: ChatStage,
        chat_stage_status: ChatStageStatus,
        terminal: bool = False,
    ) -> GatewayEvent:
        self._seq += 1
        return GatewayEvent(
            type=GatewayEventChannel.CHAT,
            event=GatewayEventName.CHAT_STATUS,
            request_id=self._request_id,
            seq=self._seq,
            data={
                "chat_stage": chat_stage,
                "chat_stage_status": chat_stage_status,
            },
            terminal=terminal,
        )

    def start_turn(self, request_id: str) -> None:
        self._seq = 0
        self._request_id = request_id


event_builder = EventBuilder()
