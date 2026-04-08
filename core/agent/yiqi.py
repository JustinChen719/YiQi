from threading import Lock

from core.utils import logger
from core.agent.chat_module import ChatModule
from core.agent.context_module import ContextModule
from core.model.factory import ModelFactory
from core.memory.factory import MemoryFactory
from core.schemas.agent import TaskGroupName
from core.agent.task_scheduler import TaskScheduler
from core.schemas.config import Config


class YiQi:
    def __init__(self, config_snapshot: Config) -> None:
        self._lifecycle_lock = Lock()
        self._task_scheduler: TaskScheduler | None = None
        self._build(config_snapshot)

    def reload(self, config_snapshot: Config) -> None:
        with self._lifecycle_lock:
            if self._task_scheduler is not None:
                self._task_scheduler.wait(group_name=TaskGroupName.CONTEXT)
            self._build(config_snapshot)

    def _build(self, config_snapshot: Config) -> None:
        logger.info(f"Loading YiQi agent {config_snapshot.yiqi.agent_name}")

        if self._task_scheduler is not None:
            self._task_scheduler.shutdown()
        self._task_scheduler = TaskScheduler(max_workers=config_snapshot.runtime.task_scheduler_max_workers)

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
            task_scheduler=self._task_scheduler,
        )
        self.chat_module = ChatModule(
            chat_model=self.models.chat_model,
            yiqi_config=config_snapshot.yiqi,
            user_config=config_snapshot.user,
        )

        logger.info(f"YiQi agent {config_snapshot.yiqi.agent_name} loaded")

    def chat(
        self,
        user_input: str,
    ):
        with self._lifecycle_lock:
            self.context_module.add_message(role="user", content=user_input)

            try:
                context_text = self.context_module.get_context(user_input=user_input)

                response_content: str = ""
                for chunk in self.chat_module.chat(context_text):
                    if chunk.choices and chunk.choices[0].delta.content:
                        delta = chunk.choices[0].delta.content
                        response_content += delta
                        yield delta

                self.context_module.add_message(role="assistant", content=response_content)
            except Exception:
                self.context_module.rollback_message(role="user")
                raise
            finally:
                if self._task_scheduler is not None:
                    self._task_scheduler.wait(group_name=TaskGroupName.CONTEXT)

    def print_usage(self):
        """
        获取模型使用情况

        Returns:
            dict: 模型使用情况
        """
        self.models.chat_model.print_usage()
        self.models.reasoning_model.print_usage()
        self.models.embedding_model.print_usage()


"""
目前我们的支付系统 'PayCore' 是基于 Java 8 开发的，由架构师张伟负责维护。数据库使用的是 Oracle，虽然稳定但维护成本很高。

张伟决定对 'PayCore' 进行重构，把语言迁移到 Go 1.20 以提升高并发性能，同时为了降本，把数据库换成了 MySQL。现在的首要任务是完成数据迁移。
"""
