from enum import Enum


class TaskWaitPolicy(str, Enum):
    IMMEDIATE = "immediate"
    BEFORE_GROUP_COMPLETE = "before_group_complete"
    DETACHED = "detached"


class TaskStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskGroupName(str, Enum):
    DEFAULT = "default"
    CONTEXT = "context"
    CHAT = "chat"
