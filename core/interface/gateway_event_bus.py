from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from threading import Condition, Lock
from time import monotonic

from core.schemas.interface.gateway import GatewayEvent, GatewayEventChannel, GatewayEventName
from core.utils import logger


@dataclass
class _TurnChannel:
    condition: Condition = field(default_factory=Condition)
    events: deque[GatewayEvent] = field(default_factory=deque)
    seq: int = 0
    closed: bool = False


class GatewayEventBus:
    """
    按 request_id 组织的轻量事件总线。

    设计目标：
    1. 生产端（YiQi/TaskScheduler）与发送端（Gateway/WS）解耦。
    2. 支持实时阻塞消费（wait_next），用于流式转发。
    3. 每个 turn 独立队列，避免多请求事件串扰。
    """

    def __init__(
        self,
        *,
        max_pending_events_per_turn: int = 2048,
    ) -> None:
        if max_pending_events_per_turn <= 0:
            raise ValueError("max_pending_events_per_turn must be greater than 0")

        self._max_pending_events_per_turn = max_pending_events_per_turn
        self._index_lock = Lock()
        self._turn_channels: dict[str, _TurnChannel] = {}

    def open_turn(self, request_id: str) -> None:
        """
        创建或重置一个 turn 通道。
        """
        normalized_request_id = self._normalize_request_id(request_id)
        channel = self._get_or_create_turn_channel(normalized_request_id)
        with channel.condition:
            channel.events.clear()
            channel.seq = 0
            channel.closed = False
            channel.condition.notify_all()

    def emit(
        self,
        *,
        request_id: str,
        channel: GatewayEventChannel,
        event: GatewayEventName,
        data: dict[str, object] | None = None,
        terminal: bool = False,
    ) -> GatewayEvent:
        gateway_event = GatewayEvent(
            type=channel,
            event=event,
            request_id=request_id,
            seq=0,
            data=dict(data or {}),
            terminal=terminal,
        )
        return self.publish(request_id=request_id, event=gateway_event)

    def publish(self, *, request_id: str, event: GatewayEvent) -> GatewayEvent:
        """
        发布事件到指定 turn 队列。
        """
        normalized_request_id = self._normalize_request_id(request_id)
        channel = self._get_or_create_turn_channel(normalized_request_id)

        with channel.condition:
            if channel.closed:
                channel.closed = False

            channel.seq += 1
            event_payload = event.model_copy(
                update={
                    "request_id": normalized_request_id,
                    "seq": channel.seq,
                }
            )
            channel.events.append(event_payload)
            dropped_count = 0
            while len(channel.events) > self._max_pending_events_per_turn:
                channel.events.popleft()
                dropped_count += 1

            if dropped_count > 0:
                logger.warning(
                    f"event_bus.overflow request_id={normalized_request_id} "
                    f"dropped={dropped_count} max_pending={self._max_pending_events_per_turn}"
                )

            channel.condition.notify_all()
            return event_payload

    def wait_next(self, *, request_id: str, timeout_seconds: float | None = None) -> GatewayEvent | None:
        """
        阻塞等待下一条事件。

        Returns:
            GatewayEvent | None:
            - 返回事件：成功读取到新事件
            - 返回 None：超时或 turn 已关闭且无剩余事件
        """
        if timeout_seconds is not None and timeout_seconds < 0:
            raise ValueError("timeout_seconds must be greater than or equal to 0")

        channel = self._get_turn_channel(request_id)
        if channel is None:
            return None

        deadline = None if timeout_seconds is None else monotonic() + timeout_seconds
        with channel.condition:
            while not channel.events:
                if channel.closed:
                    return None

                if deadline is None:
                    channel.condition.wait()
                    continue

                remaining_seconds = deadline - monotonic()
                if remaining_seconds <= 0:
                    return None
                channel.condition.wait(timeout=remaining_seconds)

            return channel.events.popleft()

    def close_turn(self, request_id: str) -> None:
        """
        标记 turn 关闭，并唤醒所有等待中的消费者。
        """
        normalized_request_id = self._normalize_request_id(request_id)
        channel = self._get_turn_channel(normalized_request_id)
        if channel is None:
            return

        with channel.condition:
            channel.events.clear()
            channel.closed = True
            channel.condition.notify_all()

        with self._index_lock:
            current_channel = self._turn_channels.get(normalized_request_id)
            if current_channel is channel:
                self._turn_channels.pop(normalized_request_id, None)

    @staticmethod
    def _normalize_request_id(request_id: str) -> str:
        normalized_request_id = request_id.strip()
        if not normalized_request_id:
            raise ValueError("request_id must be non-empty")
        return normalized_request_id

    def _get_or_create_turn_channel(self, request_id: str) -> _TurnChannel:
        with self._index_lock:
            channel = self._turn_channels.get(request_id)
            if channel is None:
                channel = _TurnChannel()
                self._turn_channels[request_id] = channel
            return channel

    def _get_turn_channel(self, request_id: str) -> _TurnChannel | None:
        normalized_request_id = self._normalize_request_id(request_id)
        with self._index_lock:
            return self._turn_channels.get(normalized_request_id)
