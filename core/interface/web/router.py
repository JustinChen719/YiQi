from __future__ import annotations

import asyncio
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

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


class WebRouter:
    static_dir = STATIC_DIR

    @classmethod
    def create(cls, gateway: "Gateway") -> APIRouter:
        router = APIRouter()

        @router.get("/")
        async def control_ui() -> FileResponse:
            return FileResponse(INDEX_PATH, media_type="text/html")

        @router.get("/health")
        async def health() -> dict[str, bool]:
            return {"ok": True}

        @router.websocket("/ws/chat")
        async def ws_chat(websocket: WebSocket):
            await websocket.accept()
            session_id = websocket.query_params.get("session_id") or str(uuid.uuid4())
            await websocket.send_json(system_message("connected", {"session_id": session_id}))

            queue: asyncio.Queue[WsUserMessage | None] = asyncio.Queue()
            in_flight = False
            loop = asyncio.get_running_loop()

            async def worker():
                nonlocal in_flight
                while True:
                    inbound = await queue.get()
                    if inbound is None:
                        break

                    in_flight = True
                    await websocket.send_json(system_message("processing", {"request_id": inbound.request_id}))
                    await _stream_gateway_events(
                        websocket=websocket,
                        gateway=gateway,
                        session_id=session_id,
                        inbound=inbound,
                        loop=loop,
                    )
                    in_flight = False

            worker_task = asyncio.create_task(worker())
            try:
                while True:
                    raw_text = await websocket.receive_text()
                    inbound, error = parse_client_message(raw_text)
                    if error:
                        await websocket.send_json(error_message(None, "bad_request", error))
                        continue

                    await websocket.send_json(ack_message(inbound.request_id))
                    if in_flight or queue.qsize() > 0:
                        await websocket.send_json(
                            system_message(
                                "queued",
                                {
                                    "request_id": inbound.request_id,
                                    "queue_size": queue.qsize() + 1,
                                },
                            )
                        )
                    await queue.put(inbound)
            except WebSocketDisconnect:
                logger.info(f"WebSocket disconnected session_id={session_id}")
            except Exception as e:
                logger.error(f"WebSocket session failed session_id={session_id}: {e}")
            finally:
                await queue.put(None)
                await worker_task

        return router


async def _stream_gateway_events(
    websocket: WebSocket,
    gateway: "Gateway",
    session_id: str,
    inbound: WsUserMessage,
    loop: asyncio.AbstractEventLoop,
):
    out_queue: asyncio.Queue[object] = asyncio.Queue()
    sentinel = object()

    def produce_events():
        try:
            request = GatewayRequest(
                input_text=inbound.text,
                source=SourceType.WEB,
                session_id=session_id,
            )
            for event in gateway.handle_web_request(request=request):
                loop.call_soon_threadsafe(out_queue.put_nowait, event)
        except Exception as e:
            loop.call_soon_threadsafe(out_queue.put_nowait, e)
        finally:
            loop.call_soon_threadsafe(out_queue.put_nowait, sentinel)

    producer_task = asyncio.create_task(asyncio.to_thread(produce_events))
    try:
        await _drain_events(websocket, out_queue, inbound.request_id, sentinel)
    except Exception as e:
        logger.error(f"Failed to stream gateway events request_id={inbound.request_id}: {e}")
        await websocket.send_json(
            error_message(inbound.request_id, "internal_error", "Failed to stream response")
        )
    finally:
        await producer_task


async def _drain_events(
    websocket: WebSocket,
    out_queue: asyncio.Queue[object],
    request_id: str,
    sentinel: object,
):
    done_sent = False
    has_error = False
    while True:
        item = await out_queue.get()
        if item is sentinel:
            if not done_sent and not has_error:
                await websocket.send_json(done_message(request_id))
            break

        if isinstance(item, Exception):
            await websocket.send_json(error_message(request_id, "internal_error", str(item)))
            has_error = True
            break

        event: GatewayEvent = item
        event_type = event.type
        content = event.content

        if event_type == EventType.DELTA:
            await websocket.send_json(delta_message(request_id, content))
            continue

        if event_type == EventType.DONE:
            await websocket.send_json(done_message(request_id))
            done_sent = True
            continue

        if event_type == EventType.ERROR:
            await websocket.send_json(error_message(request_id, "dispatch_error", content))
            has_error = True
            continue

        if event_type == EventType.SYSTEM:
            await websocket.send_json(system_message("gateway", {"request_id": request_id, "message": content}))
            continue
