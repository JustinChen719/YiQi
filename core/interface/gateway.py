import os
import threading
import time
from collections.abc import Iterable
from threading import Event

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from core.agent.yiqi import YiQi
from core.interface.commands.command_dispatcher import CommandDispatcher, CommandResult
from core.interface.control.router import ControlRouter
from core.interface.gateway_event_bus import GatewayEventBus
from core.interface.web import WebRouter
from core.schemas import Config
from core.schemas.interface.control import ControlResponse
from core.schemas.interface.gateway import (
    GatewayEvent,
    GatewayEventChannel,
    GatewayEventName,
    GatewayRequest,
    GatewayStatus,
)
from core.utils import clock, logger


class Gateway:
    def __init__(
        self,
        config_snapshot: Config,
        stop_event: Event,
    ) -> None:
        logger.info("Gateway initializing...")
        runtime_config = config_snapshot.runtime
        self._host = runtime_config.host
        self._port = runtime_config.port
        self._event_bus = GatewayEventBus()
        self._agent: YiQi = YiQi(config_snapshot, event_bus=self._event_bus)
        self._stop_event: Event = stop_event
        self._command_dispatcher: CommandDispatcher = CommandDispatcher(
            agent=self._agent,
            gateway=self,
            stop_event=stop_event,
        )

        WebRouter.ensure_dist_ready()
        app = FastAPI()
        app.include_router(ControlRouter.create(gateway=self))
        app.include_router(WebRouter.create(gateway=self))
        app.mount("/assets", StaticFiles(directory=WebRouter.assets_dir), name="assets")
        self._server = uvicorn.Server(
            config=uvicorn.Config(
                app=app,
                host=self._host,
                port=self._port,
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

    def handle_control_request(self, request: GatewayRequest) -> ControlResponse:
        input_text: str = request.input_text.strip()
        command_result: CommandResult = self._command_dispatcher.execute(command_line=input_text)
        return ControlResponse(ok=command_result.ok, message=command_result.message)

    def handle_web_request(self, request: GatewayRequest) -> Iterable[GatewayEvent]:
        input_text: str = request.input_text.strip()
        request_id = (request.request_id or str(clock.now())).strip()
        if not request_id:
            request_id = str(clock.now())

        if input_text.startswith("/"):
            # 用户指令
            self._event_bus.open_turn(request_id)
            command_result: CommandResult = self._command_dispatcher.execute(command_line=input_text[1:].strip())
            try:
                if not command_result.ok:
                    yield self._event_bus.emit(
                        request_id=request_id,
                        channel=GatewayEventChannel.ERROR,
                        event=GatewayEventName.ERROR,
                        data={"code": "dispatch_error", "message": command_result.message},
                    )
                yield self._event_bus.emit(
                    request_id=request_id,
                    channel=GatewayEventChannel.COMMAND,
                    event=GatewayEventName.COMMAND_RESULT,
                    terminal=True,
                    data={"ok": command_result.ok, "message": command_result.message},
                )
            finally:
                self._event_bus.close_turn(request_id)
        else:
            # 用户对话
            self._event_bus.open_turn(request_id)
            chat_thread = threading.Thread(
                target=self._agent.chat,
                kwargs={"user_input": input_text, "request_id": request_id},
                daemon=True,
            )
            chat_thread.start()

            terminal_sent = False
            try:
                while True:
                    next_event = self._event_bus.wait_next(request_id=request_id, timeout_seconds=0.2)
                    if next_event is not None:
                        yield next_event
                        if next_event.terminal:
                            terminal_sent = True
                            break
                        continue

                    if chat_thread.is_alive():
                        continue
                    break
            finally:
                chat_thread.join(timeout=0.2)
                if not terminal_sent:
                    yield self._event_bus.emit(
                        request_id=request_id,
                        channel=GatewayEventChannel.CHAT,
                        event=GatewayEventName.CHAT_ABORTED,
                        terminal=True,
                        data={"code": "stream_closed", "message": "chat stream ended without terminal event"},
                    )
                self._event_bus.close_turn(request_id)
