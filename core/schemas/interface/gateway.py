from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from core.utils import clock


class SourceType(str, Enum):
    WEB = "web"
    CONTROL = "control"


class GatewayRequest(BaseModel):
    input_text: str
    source: SourceType
    session_id: str = "default"
    request_id: str | None = None


class ChatStage(str, Enum):
    CONTEXT_PREPARE = "context.prepare"  # 组装本轮可用上下文（短期/长期记忆等）
    MEMORY_EXTRACT = "memory.extract"  # 从对话中提取结构化事实与关键词
    MEMORY_RECALL = "memory.recall"  # 基于关键词召回长期记忆
    RESPONSE_GENERATE = "response.generate"  # 调用模型生成回复
    MEMORY_CURATE = "memory.curate"  # 对候选记忆动作做整理归并
    MEMORY_COMMIT = "memory.commit"  # 将整理后的动作提交到存储
    FINALIZE = "finalize"  # 本轮收尾阶段


class ChatStageStatus(str, Enum):
    RUNNING = "running"  # 阶段执行中
    SUCCESS = "success"  # 阶段执行成功
    FAILED = "failed"  # 阶段执行失败
    SKIPPED = "skipped"  # 阶段被跳过


class GatewayEventChannel(str, Enum):
    SESSION = "session"  # 会话生命周期事件
    CHAT = "chat"  # 对话链路事件
    COMMAND = "command"  # 命令执行事件
    ERROR = "error"  # 程序错误事件
    SYSTEM = "system"  # 系统日志或内部通知事件


class GatewayEventName(str, Enum):
    SESSION_READY = "session.ready"  # 会话建立完成，可开始交互
    SESSION_CONTEXT = "session.context"  # 上下文同步信息
    CHAT_ACCEPTED = "chat.accepted"  # 本轮输入已被接收
    CHAT_STATUS = "chat.status"  # 本轮处理阶段状态更新
    CHAT_DELTA = "chat.delta"  # 流式增量回复片段
    CHAT_DONE = "chat.done"  # 本轮回复完成（含最终内容/用量）
    CHAT_ABORTED = "chat.aborted"  # 本轮异常中止
    COMMAND_RESULT = "command.result"  # 命令执行结果
    ERROR = "error"  # 非终止型错误事件
    SYSTEM_LOG = "system.log"  # 系统日志事件


class GatewayEvent(BaseModel):
    type: GatewayEventChannel
    event: GatewayEventName
    request_id: str | None = None
    seq: int = Field(..., ge=0)
    data: dict[str, Any] = Field(default_factory=dict)
    ts_ms: int = Field(default_factory=clock.now)
    terminal: bool = False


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
