from typing import Literal

from core.configs.prompts.context import build_context_text
from core.memory import LongTermMemory, ShortTermMemory
from core.schemas.config import UserConfig, YiQiConfig
from core.schemas.memory import Action, Fact
from core.utils import logger, message_renderer


class ContextModule:
    def __init__(
        self,
        short_term_memory: ShortTermMemory,
        long_term_memory: LongTermMemory,
        user_config: UserConfig,
        yiqi_config: YiQiConfig,
    ) -> None:
        self._short_term_memory = short_term_memory
        self._long_term_memory = long_term_memory
        self._user_config = user_config
        self._yiqi_config = yiqi_config

        logger.info("Context module loaded")

    def add_message(self, role: Literal["user", "assistant", "tool"], content: str) -> None:
        """
        向上下文添加消息。

        Args:
            role (Literal["user", "assistant", "tool"]): 消息发送者角色。
            content (str): 消息内容。
        """
        self._short_term_memory.add(role=role, content=content)

    def prepare_conversation_texts(self) -> tuple[str, str, str]:
        """
        准备本轮所需的对话文本输入。

        Returns:
            tuple[str, str, str]:
            1) 用于记忆提取的最近对话文本（trace=False）
            2) 用于主对话上下文的最近对话文本（trace=True）
            3) 最近一次压缩上下文文本
        """
        context_messages, last_compacted_context_text = self._short_term_memory.get_context()
        recent_conversation_text_for_memory: str = message_renderer.render(
            messages=context_messages,
            user_config=self._user_config,
            yiqi_config=self._yiqi_config,
            trace=False,  # 记忆提取链路不混入工具调用轨迹，保证 source integrity。
        )
        recent_conversation_text: str = message_renderer.render(
            messages=context_messages,
            user_config=self._user_config,
            yiqi_config=self._yiqi_config,
            trace=True,  # 主上下文保留工具链路信息，增强可解释性。
        )
        return recent_conversation_text_for_memory, recent_conversation_text, last_compacted_context_text

    def extract_facts(self, *, conversation_text: str, user_input: str) -> tuple[list[Fact], list[str], list[str]]:
        return self._long_term_memory.extract_facts(
            conversation_text=conversation_text,
            user_input=user_input,
        )

    def recall(self, *, entity_keywords: list[str], fact_keywords: list[str]) -> list[Fact]:
        return self._long_term_memory.recall(
            entity_keywords=entity_keywords,
            fact_keywords=fact_keywords,
        )

    def curate_from_facts(self, *, facts: list[Fact]) -> list[Action] | None:
        candidate_actions = self._long_term_memory.build_candidate_actions(facts=facts)
        return self._long_term_memory.curate_candidate_actions(candidate_actions=candidate_actions)

    def commit_curated_actions(self, *, curated_actions: list[Action]) -> None:
        """
        执行actions

        """
        self._long_term_memory.commit_curated_actions(curated_actions=curated_actions)

    def build_context(
        self,
        *,
        user_input: str,
        recent_conversation_text: str,
        last_compacted_context_text: str,
        recalled_facts: list[Fact],
    ) -> str:
        recalled_memory_text = "\n".join([f"- {fact}" for fact in recalled_facts]) if recalled_facts else ""
        return build_context_text(
            agent_name=self._yiqi_config.agent_name,
            user_name=self._user_config.user_name,
            current_user_input_text=user_input,
            recent_conversation_text=recent_conversation_text,
            last_compacted_context_text=last_compacted_context_text,
            recalled_memory_text=recalled_memory_text,
        )

    def rollback_message(self, role: Literal["user", "assistant"]) -> bool:
        """
        回滚最后一条指定角色消息。

        Args:
            role (Literal["user", "assistant"]): 消息角色。

        Returns:
            bool: 是否成功。
        """
        return self._short_term_memory.remove_last_message(role)
