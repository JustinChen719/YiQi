from typing import Literal
from openai.types.chat import ChatCompletionMessageParam

from core.utils import logger, message
from core.schemas.memory import Fact
from core.schemas.config import UserConfig, YiQiConfig
from core.schemas.agent import TaskGroupName, TaskWaitPolicy
from core.configs.prompts.context import build_context_text
from core.memory import ShortTermMemory, LongTermMemory
from core.agent.task_scheduler import TaskScheduler


class ContextModule:
    def __init__(
        self,
        short_term_memory: ShortTermMemory,
        long_term_memory: LongTermMemory,
        user_config: UserConfig,
        yiqi_config: YiQiConfig,
        task_scheduler: TaskScheduler,
    ):
        self._short_term_memory = short_term_memory
        self._long_term_memory = long_term_memory
        self._user_config = user_config
        self._yiqi_config = yiqi_config
        self._task_scheduler = task_scheduler

        logger.info("Context module loaded")

    def add_message(self, role: Literal["user", "assistant", "tool"], content: str):
        """
        向上下文添加消息

        【耗时任务】role为assistant时，触发尝试压缩上下文耗时任务。

        Args:
            role (Literal["user", "assistant", "tool"]): 消息发送者的角色，可选值为 "user"（用户）、"assistant"（助手）或 "tool"（工具）。
            content (str): 消息的具体内容。
        """
        return self._task_scheduler.submit(
            group_name=TaskGroupName.CONTEXT,
            task_name="context_module.short_term_memory.add",
            task_fn=self._short_term_memory.add,
            role=role,
            content=content,
            wait_policy=TaskWaitPolicy.IMMEDIATE,  # 短期记忆默认阻塞，等待添加和压缩完毕
        )

    def get_context(self, user_input: str) -> str:
        """
        获取修饰后的上下文消息。

        【耗时任务】
        1. 从当前短期记忆中提取结构化事实与召回关键词
        2. 根据提取出的事实异步写入候选记忆，并按策略触发反思提交
        3. 根据召回关键词同步检索长期记忆

        Args:
            user_input (str): 用户当前的输入内容。

        Returns:
            str: 当前回合的 context text。
        """
        # 获取当前可见的短期记忆和最近一次压缩结果，供后续提取与组装 context text 使用。
        context_messages, last_compacted_context_text = self._short_term_memory.get_context()
        recent_conversation_text_for_memory: str = message.render(
            messages=context_messages,
            user_config=self._user_config,
            yiqi_config=self._yiqi_config,
            trace=False,  # 记忆抽取链路避免把工具轨迹等调试信息混入 extraction 输入，保证 source integrity。
        )
        recent_conversation_text: str = message.render(
            messages=context_messages,
            user_config=self._user_config,
            yiqi_config=self._yiqi_config,
            trace=True,  # 对话主上下文仍保留 trace=True，维持现有可解释性与调试可观测性。
        )

        # 先统一提取本轮事实与召回关键词，后续的 add / recall 共用这份结果。
        facts, entity_keywords, fact_keywords = self._task_scheduler.submit(
            group_name=TaskGroupName.CONTEXT,
            task_name="context_module.long_term_memory.extract_facts",
            task_fn=self._long_term_memory.extract_facts,
            conversation_text=recent_conversation_text_for_memory,
            user_input=user_input,
            wait_policy=TaskWaitPolicy.IMMEDIATE,
        ).result()

        # 长期记忆模块负责把本轮 facts 转成候选动作并入队，curator 在入队尾部判断是否触发提交。
        self._task_scheduler.submit(
            group_name=TaskGroupName.CONTEXT,
            task_name="context_module.long_term_memory.build_candidate_actions",
            task_fn=self._long_term_memory.build_candidate_actions,
            facts=facts,
            wait_policy=TaskWaitPolicy.BEFORE_GROUP_COMPLETE,
        )

        # 长期记忆召回会直接影响本轮上下文构造，因此这里同步等待结果。
        recalled_facts: list[Fact] = self._task_scheduler.submit(
            group_name=TaskGroupName.CONTEXT,
            task_name="context_module.long_term_memory.recall",
            task_fn=self._long_term_memory.recall,
            entity_keywords=entity_keywords,
            fact_keywords=fact_keywords,
            wait_policy=TaskWaitPolicy.IMMEDIATE,
        ).result()
        recalled_memory_text = "\n".join([f"- {fact}" for fact in recalled_facts]) if recalled_facts else ""

        context_text = build_context_text(
            agent_name=self._yiqi_config.agent_name,
            user_name=self._user_config.user_name,
            current_user_input_text=user_input,
            recent_conversation_text=recent_conversation_text,
            last_compacted_context_text=last_compacted_context_text,
            recalled_memory_text=recalled_memory_text,
        )
        return context_text

    def rollback_message(self, role: Literal["user", "assistant"]) -> bool:
        """
        回滚最后一条指定角色消息。

        Args:
            role (Literal["user", "assistant"]): 消息角色。

        Returns:
            bool: 是否成功。
        """
        return self._short_term_memory.remove_last_message(role)
