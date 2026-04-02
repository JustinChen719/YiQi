from __future__ import annotations

import asyncio
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel

from core.schemas.interface.gateway import EventType, GatewayEvent, GatewayRequest, SourceType
from core.interface.web.ws_protocol import (
    WsUserMessage,
    ack_message,
    delta_message,
    done_message,
    error_message,
    parse_client_message,
    system_message,
)
from core.utils import logger

if TYPE_CHECKING:
    from core.interface.gateway import Gateway


STATIC_DIR = Path(__file__).resolve().parent / "static"
INDEX_PATH = STATIC_DIR / "index.html"


@dataclass
class WebSocketConnectionContext:
    # 单个 WebSocket 连接在服务端的运行时状态。
    websocket: WebSocket
    connection_id: str
    queue: asyncio.Queue[WsUserMessage | None]
    loop: asyncio.AbstractEventLoop
    in_flight: bool = False
    client_gone: bool = False


class WebRouter:
    static_dir = STATIC_DIR
    # 显式全局串行锁：所有聊天请求都必须依次进入 Agent。
    _chat_lock: asyncio.Lock | None = None

    @classmethod
    def create(cls, gateway: "Gateway") -> APIRouter:
        router: APIRouter = APIRouter()

        @router.get("/")
        async def control_ui() -> FileResponse:
            return FileResponse(INDEX_PATH, media_type="text/html")

        @router.get("/health")
        async def health() -> dict[str, bool]:
            return {"ok": True}

        @router.websocket("/ws/chat")
        async def ws_chat(websocket: WebSocket) -> None:
            await cls._handle_chat_websocket(websocket=websocket, gateway=gateway)

        return router

    @classmethod
    def _get_chat_lock(cls) -> asyncio.Lock:
        if cls._chat_lock is None:
            cls._chat_lock = asyncio.Lock()
        return cls._chat_lock

    @classmethod
    async def _handle_chat_websocket(cls, websocket: WebSocket, gateway: "Gateway") -> None:
        await websocket.accept()
        connection: WebSocketConnectionContext = WebSocketConnectionContext(
            websocket=websocket,
            connection_id=websocket.query_params.get("session_id") or str(uuid.uuid4()),
            queue=asyncio.Queue(),
            loop=asyncio.get_running_loop(),
        )
        # 这里只返回连接标识，当前并不承诺隔离会话上下文。
        await cls._send_ws_payload(
            connection,
            system_message("connected", {"session_id": connection.connection_id}),
        )

        worker_task = asyncio.create_task(cls._run_connection_worker(connection=connection, gateway=gateway))
        try:
            await cls._receive_client_messages(connection)
        except WebSocketDisconnect:
            cls._mark_connection_closed(connection)
            logger.info(f"WebSocket disconnected connection_id={connection.connection_id}")
        except Exception as e:
            cls._mark_connection_closed(connection)
            logger.error(f"WebSocket connection failed connection_id={connection.connection_id}: {e}")
        finally:
            await connection.queue.put(None)
            await worker_task

    @classmethod
    async def _receive_client_messages(cls, connection: WebSocketConnectionContext) -> None:
        while True:
            # 接收前端消息，完成协议校验后只负责确认并入队，不在这里直接执行业务。
            raw_text = await connection.websocket.receive_text()
            inbound, error = parse_client_message(raw_text)
            if error:
                if not await cls._send_ws_payload(connection, error_message(None, "bad_request", error)):
                    return
                continue

            if inbound is None or not await cls._send_ws_payload(connection, ack_message(inbound.request_id)):
                return
            if cls._should_mark_as_queued(connection):
                if not await cls._send_ws_payload(
                    connection,
                    system_message(
                        "queued",
                        {
                            "request_id": inbound.request_id,
                            "queue_size": connection.queue.qsize() + 1,
                        },
                    ),
                ):
                    return
            await connection.queue.put(inbound)

    @classmethod
    def _should_mark_as_queued(cls, connection: WebSocketConnectionContext) -> bool:
        return connection.in_flight or connection.queue.qsize() > 0 or cls._get_chat_lock().locked()

    @classmethod
    async def _run_connection_worker(cls, connection: WebSocketConnectionContext, gateway: "Gateway") -> None:
        while True:
            # 每个连接先消费自己的本地队列，再通过全局锁保证跨连接也严格串行。
            inbound: WsUserMessage | None = await connection.queue.get()
            if inbound is None:
                break

            connection.in_flight = True
            try:
                async with cls._get_chat_lock():
                    await cls._send_ws_payload(
                        connection,
                        system_message("processing", {"request_id": inbound.request_id}),
                    )
                    await cls._stream_gateway_events(
                        connection=connection,
                        gateway=gateway,
                        inbound=inbound,
                    )
            finally:
                connection.in_flight = False

    @classmethod
    async def _stream_gateway_events(
        cls,
        connection: WebSocketConnectionContext,
        gateway: "Gateway",
        inbound: WsUserMessage,
    ) -> None:
        out_queue: asyncio.Queue[GatewayEvent | Exception | object] = asyncio.Queue()
        sentinel = object()

        def produce_events() -> None:
            try:
                # Gateway 仍是同步迭代接口，这里放到后台线程里产出事件，再回投到当前事件循环。
                request = GatewayRequest(
                    input_text=inbound.text,
                    source=SourceType.WEB,
                    session_id=connection.connection_id,
                )
                for event in gateway.handle_web_request(request=request):
                    connection.loop.call_soon_threadsafe(out_queue.put_nowait, event)
            except Exception as e:
                connection.loop.call_soon_threadsafe(out_queue.put_nowait, e)
            finally:
                connection.loop.call_soon_threadsafe(out_queue.put_nowait, sentinel)

        producer_task = asyncio.create_task(asyncio.to_thread(produce_events))
        try:
            await cls._drain_gateway_events(connection, out_queue, inbound.request_id, sentinel)
        except Exception as e:
            logger.error(f"Failed to stream gateway events request_id={inbound.request_id}: {e}")
            await cls._send_ws_payload(
                connection,
                error_message(inbound.request_id, "internal_error", "Failed to stream response"),
            )
        finally:
            await producer_task

    @classmethod
    async def _drain_gateway_events(
        cls,
        connection: WebSocketConnectionContext,
        out_queue: asyncio.Queue[GatewayEvent | Exception | object],
        request_id: str,
        sentinel: object,
    ) -> None:
        done_sent = False
        has_error = False
        while True:
            # 顺序消费 Gateway 事件，并映射成前端约定的 WebSocket 消息协议。
            # 若连接已经断开，则继续消费直到结束，但不再尝试向客户端发送。
            item: GatewayEvent | Exception | object = await out_queue.get()
            if item is sentinel:
                if not done_sent and not has_error:
                    await cls._send_ws_payload(connection, done_message(request_id))
                return

            if isinstance(item, Exception):
                await cls._send_ws_payload(connection, error_message(request_id, "internal_error", str(item)))
                return

            if not isinstance(item, GatewayEvent):
                continue
            event: GatewayEvent = item
            if event.type == EventType.DELTA:
                await cls._send_ws_payload(connection, delta_message(request_id, event.content))
                continue

            if event.type == EventType.DONE:
                await cls._send_ws_payload(connection, done_message(request_id))
                done_sent = True
                continue

            if event.type == EventType.ERROR:
                await cls._send_ws_payload(connection, error_message(request_id, "dispatch_error", event.content))
                has_error = True
                continue

            if event.type == EventType.SYSTEM:
                await cls._send_ws_payload(
                    connection,
                    system_message("gateway", {"request_id": request_id, "message": event.content}),
                )

    @staticmethod
    def _mark_connection_closed(connection: WebSocketConnectionContext) -> None:
        connection.client_gone = True

    @classmethod
    async def _send_ws_payload(
        cls,
        connection: WebSocketConnectionContext,
        payload: BaseModel,
    ) -> bool:
        if connection.client_gone:
            return False

        try:
            await connection.websocket.send_json(payload.model_dump(mode="json", exclude_none=True))
            return True
        except WebSocketDisconnect:
            cls._mark_connection_closed(connection)
            return False
        except RuntimeError:
            cls._mark_connection_closed(connection)
            return False
