import os
import uvicorn
import time
import threading
from collections.abc import Iterable
from threading import Event
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from core.utils import logger
from core.schemas.interface.gateway import (
    EventType,
    GatewayControlResponse,
    GatewayEvent,
    GatewayRequest,
    GatewayStatus,
)
from core.agent.yiqi import YiQi
from core.interface.commands.command_dispatcher import CommandDispatcher, CommandResult
from core.interface.control.router import ControlRouter
from core.interface.web import WebRouter


class Gateway:
    def __init__(
        self,
        host: str,
        port: int,
        agent: YiQi,
        stop_event: Event,
    ) -> None:
        logger.info("Gateway initializing...")
        self._host = host
        self._port = port
        self._agent: YiQi = agent
        self._stop_event: Event = stop_event
        self._command_dispatcher: CommandDispatcher = CommandDispatcher(
            agent=agent,
            gateway=self,
            stop_event=stop_event,
        )

        app = FastAPI()
        app.include_router(ControlRouter.create(gateway=self))
        app.include_router(WebRouter.create(gateway=self))
        app.mount("/static", StaticFiles(directory=WebRouter.static_dir), name="static")
        self._server = uvicorn.Server(
            config=uvicorn.Config(
                app=app,
                host=host,
                port=port,
                log_level="info",
                access_log=False,
            )
        )
        self._thread: threading.Thread | None = None
        self._created_at_epoch: float = time.time()
        self._started_at_epoch: float | None = None
        logger.info("Gateway initialized")

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._started_at_epoch = time.time()
        self._thread = threading.Thread(target=self._server.run, daemon=True)
        self._thread.start()
        logger.info(f"Gateway started at http://{self._host}:{self._port} ws://{self._host}:{self._port}/ws/chat")

    def stop(self) -> None:
        logger.info("Gateway stopping...")
        self._server.should_exit = True
        if self._thread:
            self._thread.join(timeout=3)

    def status(self) -> GatewayStatus:
        thread = self._thread
        thread_alive: bool = bool(thread and thread.is_alive())
        command_count: int | None = None
        if hasattr(self._command_dispatcher, "_commands"):
            command_count = len(getattr(self._command_dispatcher, "_commands", {}))

        uptime_seconds: float = 0.0
        if self._started_at_epoch is not None:
            uptime_seconds = max(0.0, round(time.time() - self._started_at_epoch, 3))

        return GatewayStatus(
            pid=os.getpid(),
            host=self._host,
            port=self._port,
            http_url=f"http://{self._host}:{self._port}",
            ws_url=f"ws://{self._host}:{self._port}/ws/chat",
            process_running=thread_alive and not self._server.should_exit,
            server_should_exit=bool(self._server.should_exit),
            stop_event_set=self._stop_event.is_set(),
            thread_alive=thread_alive,
            thread_name=thread.name if thread else None,
            thread_ident=thread.ident if thread else None,
            thread_daemon=thread.daemon if thread else None,
            command_count=command_count,
            created_at_epoch=self._created_at_epoch,
            started_at_epoch=self._started_at_epoch,
            uptime_seconds=uptime_seconds,
        )

    def handle_control_request(self, request: GatewayRequest) -> GatewayControlResponse:
        input_text: str = request.input_text.strip()
        command_result: CommandResult = self._command_dispatcher.execute(command_line=input_text)
        return GatewayControlResponse(ok=command_result.ok, content=command_result.message)

    def handle_web_request(self, request: GatewayRequest) -> Iterable[GatewayEvent]:
        input_text: str = request.input_text.strip()
        if input_text.startswith("/"):
            # 用户指令
            command_result: CommandResult = self._command_dispatcher.execute(command_line=input_text[1:].strip())
            yield GatewayEvent(
                type=EventType.ERROR if not command_result.ok else EventType.SYSTEM,
                content=command_result.message,
            )
            yield GatewayEvent(
                type=EventType.DONE,
                content="",
            )
        else:
            # 用户对话
            try:
                for delta in self._agent.chat(user_input=input_text):
                    yield GatewayEvent(
                        type=EventType.DELTA,
                        content=delta,
                        role="assistant",
                    )
                yield GatewayEvent(
                    type=EventType.DONE,
                    content="",
                )
            except Exception as e:
                yield GatewayEvent(
                    type=EventType.ERROR,
                    content=str(e),
                )
