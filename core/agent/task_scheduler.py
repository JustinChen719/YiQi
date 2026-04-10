from __future__ import annotations

from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from threading import Lock
from typing import TYPE_CHECKING, Any, Callable

from core.schemas.agent import TaskExecutionMode, TaskGroupName, TaskGroupSpec, TaskStatus
from core.schemas.interface import ChatStage, ChatStageStatus, GatewayEventChannel, GatewayEventName
from core.utils import clock, logger

if TYPE_CHECKING:
    from core.interface.gateway_event_bus import GatewayEventBus


@dataclass
class Task:
    group: TaskGroupName
    stage: ChatStage
    name: str
    request_id: str | None = None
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
    def __init__(self, max_workers: int = 4, event_bus: "GatewayEventBus | None" = None) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers)
        self._lock = Lock()
        self._event_bus = event_bus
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
        request_id: str | None = None,
        **kwargs: Any,
    ) -> Future[Any]:
        task = Task(
            group=group_name,
            stage=stage,
            name=task_name,
            request_id=request_id,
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
        self.mark_stage_running(group_name=task.group, stage=task.stage, request_id=task.request_id)
        with self._lock:
            self._groups[task.group].update_time = clock.now()
        logger.debug(f"[{task.group.value}] {task.name} running")

        try:
            result = task.fn(**kwargs)
        except Exception as exc:
            task.status = TaskStatus.FAILED
            task.error = str(exc)
            task.finish_time = clock.now()
            self.mark_stage_failed(group_name=task.group, stage=task.stage, request_id=task.request_id, error=str(exc))
            with self._lock:
                group = self._groups[task.group]
                group.tasks.pop(task.name, None)
                group.failed_tasks.append(task)
                group.update_time = clock.now()
            logger.debug(f"[{task.group.value}] {task.name} failed: {exc}")
            raise

        task.status = TaskStatus.COMPLETED
        task.finish_time = clock.now()
        self.mark_stage_success(group_name=task.group, stage=task.stage, request_id=task.request_id)
        with self._lock:
            group = self._groups[task.group]
            group.tasks.pop(task.name, None)
            group.completed_tasks.append(task)
            group.update_time = clock.now()
        logger.debug(f"[{task.group.value}] {task.name} completed")
        return result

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

    def mark_stage_running(self, *, group_name: TaskGroupName, stage: ChatStage, request_id: str | None = None) -> None:
        self._mark_stage(group_name=group_name, stage=stage, status=ChatStageStatus.RUNNING, request_id=request_id)

    def mark_stage_success(self, *, group_name: TaskGroupName, stage: ChatStage, request_id: str | None = None) -> None:
        self._mark_stage(group_name=group_name, stage=stage, status=ChatStageStatus.SUCCESS, request_id=request_id)

    def mark_stage_failed(
        self, *, group_name: TaskGroupName, stage: ChatStage, request_id: str | None = None, error: str
    ) -> None:
        self._mark_stage(
            group_name=group_name,
            stage=stage,
            status=ChatStageStatus.FAILED,
            error=error,
            request_id=request_id,
        )

    def mark_stage_skipped(self, *, group_name: TaskGroupName, stage: ChatStage, request_id: str | None = None) -> None:
        self._mark_stage(group_name=group_name, stage=stage, status=ChatStageStatus.SKIPPED, request_id=request_id)

    def _mark_stage(
        self,
        *,
        group_name: TaskGroupName,
        stage: ChatStage,
        status: ChatStageStatus,
        error: str | None = None,
        request_id: str | None = None,
    ) -> None:
        with self._lock:
            group = self._groups[group_name]
            previous_status = group.stage_statuses.get(stage)
            if previous_status == status and error is None:
                return
            group.stage_statuses[stage] = status
            group.update_time = clock.now()
        if request_id and self._event_bus is not None:
            payload: dict[str, object] = {
                "group": group_name.value,
                "chat_stage": stage.value,
                "chat_stage_status": status.value,
            }
            if error:
                payload["error"] = error
            self._event_bus.emit(
                request_id=request_id,
                channel=GatewayEventChannel.CHAT,
                event=GatewayEventName.CHAT_STATUS,
                data=payload,
            )
