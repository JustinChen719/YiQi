import time
from threading import Lock

from core.agent.chat_module import ChatModule
from core.agent.context_module import ContextModule
from core.agent.pipelines import CurationPipeline
from core.agent.task_scheduler import TaskScheduler
from core.interface.gateway_event_bus import GatewayEventBus
from core.memory.factory import MemoryFactory
from core.model.factory import ModelFactory
from core.schemas.agent import TaskGroupName
from core.schemas.config import Config
from core.schemas.interface import ChatStage, GatewayEventChannel, GatewayEventName
from core.utils import clock, logger


class YiQi:
    def __init__(self, config_snapshot: Config, event_bus: GatewayEventBus) -> None:
        self._lifecycle_lock = Lock()
        self._event_bus = event_bus
        self._task_scheduler: TaskScheduler | None = None
        self._curation_pipeline: CurationPipeline | None = None
        self._build(config_snapshot)

    def reload(self, config_snapshot: Config) -> None:
        with self._lifecycle_lock:
            if self._task_scheduler is not None:
                self._task_scheduler.wait_group(group_name=TaskGroupName.DIALOGUE)
                self._task_scheduler.wait_group(group_name=TaskGroupName.CURATION)
            self._build(config_snapshot)

    def _build(self, config_snapshot: Config) -> None:
        logger.info(f"Loading YiQi agent {config_snapshot.yiqi.agent_name}")

        if self._task_scheduler is not None:
            self._task_scheduler.shutdown()
        self._task_scheduler = TaskScheduler(
            max_workers=config_snapshot.runtime.task_scheduler_max_workers,
            event_bus=self._event_bus,
        )

        logger.info("Loading Factories...")
        self.models = ModelFactory.create(model_config=config_snapshot.models)
        self.memory = MemoryFactory.create(
            reasoning_model=self.models.reasoning_model,
            embedding_model=self.models.embedding_model,
            qdrant_config=config_snapshot.infra.qdrant,
            neo4j_config=config_snapshot.infra.neo4j,
            runtime_config=config_snapshot.runtime,
            yiqi_config=config_snapshot.yiqi,
            user_config=config_snapshot.user,
        )

        logger.info("Loading Modules...")
        self.context_module = ContextModule(
            short_term_memory=self.memory.short_term_memory,
            long_term_memory=self.memory.long_term_memory,
            user_config=config_snapshot.user,
            yiqi_config=config_snapshot.yiqi,
        )
        self.chat_module = ChatModule(
            chat_model=self.models.chat_model,
            yiqi_config=config_snapshot.yiqi,
            user_config=config_snapshot.user,
        )
        if self._task_scheduler is None:
            raise RuntimeError("Task scheduler is not initialized")
        self._curation_pipeline = CurationPipeline(
            scheduler=self._task_scheduler,
            context_module=self.context_module,
        )

        logger.info(f"YiQi agent {config_snapshot.yiqi.agent_name} loaded")

    def chat(
        self,
        user_input: str,
        request_id: str,
    ) -> None:
        normalized_request_id = request_id.strip() or str(clock.now())

        with self._lifecycle_lock:
            if self._task_scheduler is None:
                raise RuntimeError("Task scheduler is not initialized")
            if self._curation_pipeline is None:
                raise RuntimeError("Curation pipeline is not initialized")
            scheduler = self._task_scheduler

            self._event_bus.emit(
                request_id=normalized_request_id,
                channel=GatewayEventChannel.CHAT,
                event=GatewayEventName.CHAT_ACCEPTED,
                data={"input_length": len(user_input)},
            )

            self.context_module.add_message(role="user", content=user_input)
            response_content = ""

            try:
                scheduler.mark_stage_running(
                    group_name=TaskGroupName.DIALOGUE,
                    stage=ChatStage.CONTEXT_PREPARE,
                    request_id=normalized_request_id,
                )
                recent_for_memory_text, recent_conversation_text, last_compacted_context_text = (
                    self.context_module.prepare_conversation_texts()
                )
                scheduler.mark_stage_success(
                    group_name=TaskGroupName.DIALOGUE,
                    stage=ChatStage.CONTEXT_PREPARE,
                    request_id=normalized_request_id,
                )

                extract_future = scheduler.submit(
                    group_name=TaskGroupName.DIALOGUE,
                    stage=ChatStage.MEMORY_EXTRACT,
                    task_name="yiqi.context.extract_facts",
                    task_fn=self.context_module.extract_facts,
                    request_id=normalized_request_id,
                    conversation_text=recent_for_memory_text,
                    user_input=user_input,
                )
                facts, entity_keywords, fact_keywords = extract_future.result()

                self._curation_pipeline.submit_from_facts(
                    request_id=normalized_request_id,
                    facts=facts,
                )

                recall_future = scheduler.submit(
                    group_name=TaskGroupName.DIALOGUE,
                    stage=ChatStage.MEMORY_RECALL,
                    task_name="yiqi.context.recall",
                    task_fn=self.context_module.recall,
                    request_id=normalized_request_id,
                    entity_keywords=entity_keywords,
                    fact_keywords=fact_keywords,
                )
                recalled_facts = recall_future.result()

                context_text = self.context_module.build_context(
                    user_input=user_input,
                    recent_conversation_text=recent_conversation_text,
                    last_compacted_context_text=last_compacted_context_text,
                    recalled_facts=recalled_facts,
                )

                scheduler.mark_stage_running(
                    group_name=TaskGroupName.DIALOGUE,
                    stage=ChatStage.RESPONSE_GENERATE,
                    request_id=normalized_request_id,
                )
                for delta in self.chat_module.chat(context_text):
                    response_content += delta
                    self._event_bus.emit(
                        request_id=normalized_request_id,
                        channel=GatewayEventChannel.CHAT,
                        event=GatewayEventName.CHAT_DELTA,
                        data={"delta": delta},
                    )
                scheduler.mark_stage_success(
                    group_name=TaskGroupName.DIALOGUE,
                    stage=ChatStage.RESPONSE_GENERATE,
                    request_id=normalized_request_id,
                )

                self.context_module.add_message(role="assistant", content=response_content)
                scheduler.mark_stage_running(
                    group_name=TaskGroupName.DIALOGUE,
                    stage=ChatStage.FINALIZE,
                    request_id=normalized_request_id,
                )
                scheduler.mark_stage_success(
                    group_name=TaskGroupName.DIALOGUE,
                    stage=ChatStage.FINALIZE,
                    request_id=normalized_request_id,
                )

                # 对后台 CURATION 做短暂收口，尽量让本轮阶段状态完整可见。
                curation_deadline = time.monotonic() + 0.25
                while scheduler.has_pending_tasks(group_name=TaskGroupName.CURATION):
                    if time.monotonic() >= curation_deadline:
                        break
                    time.sleep(0.02)

                self._event_bus.emit(
                    request_id=normalized_request_id,
                    channel=GatewayEventChannel.CHAT,
                    event=GatewayEventName.CHAT_DONE,
                    terminal=True,
                    data={"response_content": response_content},
                )
            except Exception as e:
                scheduler.mark_stage_failed(
                    group_name=TaskGroupName.DIALOGUE,
                    stage=ChatStage.FINALIZE,
                    request_id=normalized_request_id,
                    error=str(e),
                )
                self.context_module.rollback_message(role="user")
                self._event_bus.emit(
                    request_id=normalized_request_id,
                    channel=GatewayEventChannel.ERROR,
                    event=GatewayEventName.ERROR,
                    data={"code": "internal_error", "message": str(e)},
                )
                self._event_bus.emit(
                    request_id=normalized_request_id,
                    channel=GatewayEventChannel.CHAT,
                    event=GatewayEventName.CHAT_ABORTED,
                    terminal=True,
                    data={"message": str(e)},
                )
            finally:
                scheduler.wait_group(group_name=TaskGroupName.DIALOGUE)

    def print_usage(self) -> None:
        """
        获取模型使用情况。
        """
        self.models.chat_model.print_usage()
        self.models.reasoning_model.print_usage()
        self.models.embedding_model.print_usage()
