from typing import Literal
from collections import deque
from openai.types.chat import (
    ChatCompletionMessageParam,
    ChatCompletionToolMessageParam,
    ChatCompletionUserMessageParam,
    ChatCompletionAssistantMessageParam,
)

from core.utils import logger
from core.model import ReasoningModel
from core.schemas.memory import MemoryCompactionResult
from core.configs.prompts.short_term_memory import (
    MEMORY_COMPACTION_SYSTEM_PROMPT,
    build_memory_compaction_user_prompt,
)


class ShortTermMemory:
    def __init__(
        self,
        max_message_size: int,
        context_rounds: int,
        compact_rounds: int,
        reasoning_model: ReasoningModel,
    ):
        """
        短期记忆。

        Args:
            max_message_size (int): 短期记忆中最多存储的消息数量（包括 user/assistant/tool 等所有消息）。
            context_rounds (int): 每次推理时使用的上下文消息*轮数*。
            compact_rounds (int): 触发压缩的消息轮数阈值。
            reasoning_model (ReasoningModel): 推理模型，用于总结消息。
        """
        self._max_message_size: int = max_message_size
        self._context_rounds: int = context_rounds
        self._compact_rounds: int = compact_rounds
        self._reasoning_model: ReasoningModel = reasoning_model

        # 检查参数
        max_rounds = max_message_size // 2
        if context_rounds > max_rounds:
            raise ValueError("context_rounds must be less than or equal to max_message_size // 2")
        if compact_rounds > max_rounds:
            raise ValueError("compact_rounds must be less than or equal to max_message_size // 2")
        if compact_rounds < context_rounds:
            raise ValueError("compact_rounds must be greater than or equal to context_rounds")

        self._messages: deque[ChatCompletionMessageParam] = deque(maxlen=max_message_size)
        self._last_compacted_context: str = ""  # 最后一次压缩的上下文内容

    def add(
        self,
        role: Literal["user", "assistant", "tool"],
        content: str,
        tool_call_id: str | None = None,
    ):
        """
        向短期记忆中添加一条消息。

        【耗时任务】在添加 assistant 消息后触发尝试压缩上下文耗时任务。

        Args:
            role (Literal["user", "assistant", "tool"]): 消息角色。
            content (str): 消息内容。
            tool_call_id (str | None): 工具调用 ID，仅当 role 为 tool 时需要。
        """
        if role not in ["user", "assistant", "tool"]:
            raise ValueError(f"Invalid role: {role}. Must be one of: user, assistant, tool")

        if self._messages:
            last_role = self._messages[-1]["role"]
            if role in ["user", "assistant"] and last_role in ["user", "assistant"] and role == last_role:
                raise ValueError(f"Duplicate role sequence: {role} cannot follow {last_role}.")
        else:
            # 第一条消息通常不允许 assistant、tool
            if role in ["assistant", "tool"]:
                raise ValueError("Conversation cannot start with an Assistant/Tool message.")

        if role == "user":
            message = ChatCompletionUserMessageParam(role=role, content=content)
        elif role == "assistant":
            message = ChatCompletionAssistantMessageParam(role=role, content=content)
        elif role == "tool":
            if tool_call_id is None:
                raise ValueError("Tool message must have a tool_call_id.")
            message = ChatCompletionToolMessageParam(role=role, content=content, tool_call_id=tool_call_id)

        self._messages.append(message)

        # 仅在 assistant 消息后触发压缩
        if role == "assistant":
            self._try_compact()  # * 耗时任务

        logger.debug(f"Added message to short term memory: role={role}, content_length={len(content)}")

    def _try_compact(self) -> None:
        total_rounds = sum(1 for message in self._messages if message["role"] == "user")
        if total_rounds < self._compact_rounds:
            return

        logger.info(
            f"Trigger compact short term memory: total_rounds={total_rounds}, compact_rounds={self._compact_rounds}"
        )

        # 抽取需要压缩的上下文消息
        context_messages, _ = self.get_context()
        if not context_messages:
            return

        all_messages = list(self._messages)
        compact_message_count = len(all_messages) - len(context_messages)
        if compact_message_count <= 0:
            return

        messages_to_compact = all_messages[:compact_message_count]
        lines = []
        for message in messages_to_compact:
            role = message["role"]
            content = message.get("content", "")
            lines.append(f"[{role}] {content}")

        # 压缩消息
        try:
            response = self._reasoning_model.generate_typed(
                messages=[
                    {"role": "system", "content": MEMORY_COMPACTION_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": build_memory_compaction_user_prompt(
                            previous_compacted_memory_text=self._last_compacted_context,
                            messages_to_compact_text="\n".join(lines),
                        ),
                    },
                ],
                schema=MemoryCompactionResult,
            )
            self._last_compacted_context = response.content
        except Exception as e:
            logger.error(
                "Short-term memory compaction failed: "
                f"schema=MemoryCompactionResult, "
                f"message_count_to_compact={len(messages_to_compact)}, "
                f"compacted_context_length={len(self._last_compacted_context)}, "
                f"error_type={type(e).__name__}, "
                f"error={e}"
            )
            return

        # 重新装填上下文消息
        self._messages = deque([*context_messages], maxlen=self._max_message_size)
        logger.debug(
            f"Compacted short term memory: compact_message_count={compact_message_count}, kept_recent_rounds={self._context_rounds}, message_count={len(self._messages)}"
        )

    def remove_last_message(self, role: Literal["user", "assistant"]) -> bool:
        """
        删除最后一条指定角色消息。

        Args:
            role (Literal["user", "assistant"]): 消息角色。

        Returns:
            bool: 是否删除成功。
        """
        if not self._messages:
            logger.warning("No messages to remove from short term memory")
            return False

        if self._messages[-1]["role"] != role:
            logger.warning(
                f"Skip removing last message from short term memory: expected_role={role}, actual_role={self._messages[-1]['role']}"
            )
            return False

        self._messages.pop()
        logger.debug(f"Removed last message from short term memory: role={role}")
        return True

    def clear_messages(self):
        """
        清空短期记忆中的所有消息。
        """
        self._messages.clear()
        self._last_compacted_context = ""
        logger.debug("Short term memory cleared")

    def get_context(self) -> tuple[list[ChatCompletionMessageParam], str]:
        """
        获取短期记忆中context_rounds轮的上下文消息。

        Returns:
            tuple[List[ChatCompletionMessageParam], str]: 上下文消息列表和最后压缩上下文。
        """
        if not self._messages:
            return [], ""

        picked_messages = self._pick_rounds(self._context_rounds)
        return picked_messages, self._last_compacted_context

    def _pick_rounds(self, rounds: int) -> list[ChatCompletionMessageParam]:
        picked: list[ChatCompletionMessageParam] = []
        user_count = 0

        for msg in reversed(self._messages):
            picked.append(msg)
            if msg.get("role") == "user":
                user_count += 1
                if user_count >= rounds:
                    break

        picked.reverse()
        while picked and picked[0].get("role") != "user":
            picked.pop(0)
        return picked
