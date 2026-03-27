from __future__ import annotations
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from enum import Enum
from threading import Lock
from typing import Any, Callable

from core.utils import logger, time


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
    CHAT = "chat"


@dataclass
class Task:
    name: str
    wait_policy: TaskWaitPolicy
    status: TaskStatus = TaskStatus.PENDING
    fn: Callable[..., Any] | None = None
    future: Future[Any] | None = None
    error: str | None = None
    create_time: int | None = None
    start_time: int | None = None
    finish_time: int | None = None


@dataclass
class TaskGroup:
    tasks: dict[str, Task] = field(default_factory=dict)
    completed_tasks: list[Task] = field(default_factory=list)
    failed_tasks: list[Task] = field(default_factory=list)
    create_time: int = field(default_factory=time.now)
    update_time: int | None = None


class TaskScheduler:
    def __init__(self, max_workers: int = 4):
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._lock = Lock()
        self._groups: dict[TaskGroupName, TaskGroup] = {group_name: TaskGroup() for group_name in TaskGroupName}

    def submit(
        self,
        group_name: TaskGroupName,
        task_name: str,
        task_fn: Callable[..., Any],
        *args: Any,
        wait_policy: TaskWaitPolicy = TaskWaitPolicy.BEFORE_GROUP_COMPLETE,
        **kwargs: Any,
    ) -> Future[Any]:
        task = Task(
            name=task_name,
            wait_policy=wait_policy,
            fn=task_fn,
            create_time=time.now(),
        )
        with self._lock:
            if group_name not in self._groups:
                self._groups[group_name] = TaskGroup()
            self._groups[group_name].tasks[task_name] = task
            self._groups[group_name].update_time = time.now()

        future = self._executor.submit(
            self._run_task,
            group_name,
            task,
            *args,
            **kwargs,
        )
        with self._lock:
            task.future = future
            self._groups[group_name].update_time = time.now()

        if wait_policy == TaskWaitPolicy.IMMEDIATE:
            future.result()
        return future

    def wait(
        self,
        group_name: TaskGroupName,
        wait_policy: TaskWaitPolicy | None = None,
    ) -> None:
        with self._lock:
            tasks = list(self._groups.get(group_name, TaskGroup()).tasks.values())

        for task in tasks:
            if wait_policy is None:
                if task.wait_policy == TaskWaitPolicy.DETACHED:
                    continue
            elif task.wait_policy != wait_policy:
                continue
            if task.future is None:
                continue
            task.future.result()

        logger.debug(f"[{group_name}] wait complete")

    def shutdown(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=False)

    def _run_task(
        self,
        group_name: TaskGroupName,
        task: Task,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        if task.fn is None:
            raise ValueError(f"Task {task.name} has no function")

        task.status = TaskStatus.RUNNING
        task.start_time = time.now()
        with self._lock:
            self._groups[group_name].update_time = time.now()
        logger.debug(f"[{group_name}] {task.name} running")

        try:
            result = task.fn(*args, **kwargs)
        except Exception as exc:
            task.status = TaskStatus.FAILED
            task.error = str(exc)
            task.finish_time = time.now()
            with self._lock:
                self._groups[group_name].tasks.pop(task.name, None)
                self._groups[group_name].failed_tasks.append(task)
                self._groups[group_name].update_time = time.now()
            logger.debug(f"[{group_name}] {task.name} failed: {exc}")
            raise

        task.status = TaskStatus.COMPLETED
        task.finish_time = time.now()
        with self._lock:
            self._groups[group_name].tasks.pop(task.name, None)
            self._groups[group_name].completed_tasks.append(task)
            self._groups[group_name].update_time = time.now()
        logger.debug(f"[{group_name}] {task.name} completed")
        return result
