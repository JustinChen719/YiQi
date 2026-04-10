from concurrent.futures import Future
from functools import partial

from core.agent.context_module import ContextModule
from core.agent.task_scheduler import TaskScheduler
from core.schemas.agent import TaskGroupName
from core.schemas.interface import ChatStage
from core.schemas.memory import Action, Fact


class CurationPipeline:
    def __init__(
        self,
        scheduler: TaskScheduler,
        context_module: ContextModule,
    ) -> None:
        self._scheduler = scheduler
        self._context_module = context_module

    def submit_from_facts(self, *, request_id: str, facts: list[Fact]) -> Future[list[Action] | None]:
        curate_future: Future[list[Action] | None] = self._scheduler.submit(
            group_name=TaskGroupName.CURATION,
            stage=ChatStage.MEMORY_CURATE,
            task_name="pipeline.curation.curate_from_facts",
            task_fn=self._context_module.curate_from_facts,
            request_id=request_id,
            facts=facts,
        )
        curate_future.add_done_callback(partial(self._on_curate_done, request_id))
        return curate_future

    def _on_curate_done(self, request_id: str, curate_future: Future[list[Action] | None]) -> None:
        try:
            curated_actions: list[Action] | None = curate_future.result()
        except Exception:
            return

        if not curated_actions:
            self._scheduler.mark_stage_skipped(
                group_name=TaskGroupName.CURATION,
                stage=ChatStage.MEMORY_COMMIT,
                request_id=request_id,
            )
            return

        self._scheduler.submit(
            group_name=TaskGroupName.CURATION,
            stage=ChatStage.MEMORY_COMMIT,
            task_name="pipeline.curation.commit_curated_actions",
            task_fn=self._context_module.commit_curated_actions,
            request_id=request_id,
            curated_actions=curated_actions,
        )
