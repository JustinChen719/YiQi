from dataclasses import dataclass
from enum import Enum

from core.schemas.interface import ChatStage


class TaskExecutionMode(str, Enum):
    SERIAL = "serial"
    PARALLEL = "parallel"


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskGroupName(str, Enum):
    DIALOGUE = "dialogue"
    CURATION = "curation"


@dataclass(frozen=True)
class TaskGroupSpec:
    name: TaskGroupName
    blocking: bool
    execution_mode: TaskExecutionMode
    priority: int
    description: str
