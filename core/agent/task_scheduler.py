from __future__ import annotations

from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Callable

from core.schemas.agent import SchedulerStageEvent, TaskExecutionMode, TaskGroupName, TaskGroupSpec, TaskStatus
from core.schemas.interface import ChatStage, ChatStageStatus
from core.utils import clock, logger


@dataclass
class Task:
    group: TaskGroupName
    stage: ChatStage
    name: str
    fn: Callable[..., Any] | None = None
    future: Future[Any] | None = None
    status: TaskStatus = TaskStatus.PENDING
    error: str | None = None
    create_time: int = field(default_factory=clock.now)
    start_time: int | None = None
    finish_time: int | None = None


@dataclass
class TaskGroup:
    spec: TaskGroupSpec
    tasks: dict[str, Task] = field(default_factory=dict)
    completed_tasks: list[Task] = field(default_factory=list)
    failed_tasks: list[Task] = field(default_factory=list)
    stage_statuses: dict[ChatStage, ChatStageStatus] = field(default_factory=dict)
    create_time: int = field(default_factory=clock.now)
    update_time: int | None = None


class TaskScheduler:
    def __init__(self, max_workers: int = 4) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._lock = Lock()
        self._stage_events: deque[SchedulerStageEvent] = deque()
        self._group_specs: dict[TaskGroupName, TaskGroupSpec] = {
            TaskGroupName.DIALOGUE: TaskGroupSpec(
                name=TaskGroupName.DIALOGUE,
                blocking=True,
                execution_mode=TaskExecutionMode.SERIAL,
                priority=0,
                description="User-visible dialogue pipeline",
            ),
            TaskGroupName.CURATION: TaskGroupSpec(
                name=TaskGroupName.CURATION,
                blocking=False,
                execution_mode=TaskExecutionMode.SERIAL,
                priority=1,
                description="Background memory curation pipeline",
            ),
        }
        self._groups: dict[TaskGroupName, TaskGroup] = {
            group_name: TaskGroup(spec=group_spec) for group_name, group_spec in self._group_specs.items()
        }

    def submit(
        self,
        *,
        group_name: TaskGroupName,
        stage: ChatStage,
        task_name: str,
        task_fn: Callable[..., Any],
        **kwargs: Any,
    ) -> Future[Any]:
        task = Task(
            group=group_name,
            stage=stage,
            name=task_name,
            fn=task_fn,
        )
        with self._lock:
            group = self._groups[group_name]
            group.tasks[task_name] = task
            group.update_time = clock.now()

        future = self._executor.submit(self._run_task, task, **kwargs)
        with self._lock:
            task.future = future
            self._groups[group_name].update_time = clock.now()
        return future

    def _run_task(self, task: Task, **kwargs: Any) -> Any:
        if task.fn is None:
            raise ValueError(f"Task {task.name} has no function")

        task.status = TaskStatus.RUNNING
        task.start_time = clock.now()
        self.mark_stage_running(group_name=task.group, stage=task.stage)
        with self._lock:
            self._groups[task.group].update_time = clock.now()
        logger.debug(f"[{task.group.value}] {task.name} running")

        try:
            result = task.fn(**kwargs)
        except Exception as exc:
            task.status = TaskStatus.FAILED
            task.error = str(exc)
            task.finish_time = clock.now()
            self.mark_stage_failed(group_name=task.group, stage=task.stage, error=str(exc))
            with self._lock:
                group = self._groups[task.group]
                group.tasks.pop(task.name, None)
                group.failed_tasks.append(task)
                group.update_time = clock.now()
            logger.debug(f"[{task.group.value}] {task.name} failed: {exc}")
            raise

        task.status = TaskStatus.COMPLETED
        task.finish_time = clock.now()
        self.mark_stage_success(group_name=task.group, stage=task.stage)
        with self._lock:
            group = self._groups[task.group]
            group.tasks.pop(task.name, None)
            group.completed_tasks.append(task)
            group.update_time = clock.now()
        logger.debug(f"[{task.group.value}] {task.name} completed")
        return result

    def drain_stage_events(self) -> list[SchedulerStageEvent]:
        with self._lock:
            events = list(self._stage_events)
            self._stage_events.clear()
        return events

    def wait_group(self, group_name: TaskGroupName) -> None:
        with self._lock:
            tasks = list(self._groups[group_name].tasks.values())

        for task in tasks:
            if task.future is None:
                continue
            task.future.result()

        logger.debug(f"[{group_name.value}] wait complete")

    def has_pending_tasks(self, group_name: TaskGroupName) -> bool:
        with self._lock:
            return bool(self._groups[group_name].tasks)

    def shutdown(self) -> None:
        self._executor.shutdown(wait=True, cancel_futures=False)

    def mark_stage_running(self, *, group_name: TaskGroupName, stage: ChatStage) -> None:
        self._mark_stage(group_name=group_name, stage=stage, status=ChatStageStatus.RUNNING)

    def mark_stage_success(self, *, group_name: TaskGroupName, stage: ChatStage) -> None:
        self._mark_stage(group_name=group_name, stage=stage, status=ChatStageStatus.SUCCESS)

    def mark_stage_failed(self, *, group_name: TaskGroupName, stage: ChatStage, error: str) -> None:
        self._mark_stage(group_name=group_name, stage=stage, status=ChatStageStatus.FAILED, error=error)

    def mark_stage_skipped(self, *, group_name: TaskGroupName, stage: ChatStage) -> None:
        self._mark_stage(group_name=group_name, stage=stage, status=ChatStageStatus.SKIPPED)

    def _mark_stage(
        self,
        *,
        group_name: TaskGroupName,
        stage: ChatStage,
        status: ChatStageStatus,
        error: str | None = None,
    ) -> None:
        with self._lock:
            group = self._groups[group_name]
            previous_status = group.stage_statuses.get(stage)
            if previous_status == status and error is None:
                return
            group.stage_statuses[stage] = status
            group.update_time = clock.now()
            self._stage_events.append(
                SchedulerStageEvent(
                    group=group_name,
                    stage=stage,
                    status=status,
                    ts_ms=clock.now(),
                    error=error,
                )
            )
