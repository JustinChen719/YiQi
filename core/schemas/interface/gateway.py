from enum import Enum
from pydantic import BaseModel, Field


class SourceType(str, Enum):
    WEB = "web"
    CONTROL = "control"


class EventType(str, Enum):
    MESSAGE = "message"
    DELTA = "delta"
    DONE = "done"
    ERROR = "error"
    SYSTEM = "system"


class GatewayRequest(BaseModel):
    input_text: str
    source: SourceType
    session_id: str = "default"


class GatewayEvent(BaseModel):
    type: EventType
    content: str
    role: str | None = None


class GatewayControlResponse(BaseModel):
    ok: bool
    content: str


class GatewayWebResponse(BaseModel):
    ok: bool
    events: list[GatewayEvent] = Field(default_factory=list)


class GatewayStatus(BaseModel):
    pid: int
    host: str
    port: int
    http_url: str
    ws_url: str
    process_running: bool
    server_should_exit: bool
    stop_event_set: bool
    thread_alive: bool
    thread_name: str | None = None
    thread_ident: int | None = None
    thread_daemon: bool | None = None
    command_count: int | None = None
    created_at_epoch: float
    started_at_epoch: float | None = None
    uptime_seconds: float
