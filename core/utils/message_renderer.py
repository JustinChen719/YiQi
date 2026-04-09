import json
from typing import Iterable, cast

from openai.types.chat import (ChatCompletionAssistantMessageParam, ChatCompletionMessageParam,
                               ChatCompletionSystemMessageParam, ChatCompletionToolMessageParam,
                               ChatCompletionUserMessageParam)
from openai.types.chat.chat_completion_content_part_text_param import ChatCompletionContentPartTextParam

from core.schemas.config import UserConfig, YiQiConfig


class MessageRenderer:
    def render(
        self,
        messages: list[ChatCompletionMessageParam],
        user_config: UserConfig,
        yiqi_config: YiQiConfig,
        trace: bool = False,
    ) -> str:
        """
        将消息列表渲染为适合提示词消费的文本。
        `trace=False` 时仅保留对话内容；`trace=True` 时会一并记录 tool 调用与 tool 返回。

        Args:
            messages (list[ChatCompletionMessageParam]): 对话消息列表。
            user_config (UserConfig): 当前用户配置，用于解析 user 名称。
            yiqi_config (YiQiConfig): 当前 YiQi 配置，用于解析 assistant 名称。
            trace (bool, optional): 是否记录 tool 调用链路。默认关闭。

        Returns:
            str: 渲染后的多行文本。
        """
        tool_names: dict[str, str] = {}
        lines: list[str] = []

        for message in messages:
            role = message["role"]

            if role == "system":
                line = self._render_system_message(cast(ChatCompletionSystemMessageParam, message))
                if line:
                    lines.append(line)
                continue

            if role == "user":
                line = self._render_user_message(
                    cast(ChatCompletionUserMessageParam, message),
                    user_config,
                )
                if line:
                    lines.append(line)
                continue

            if role == "assistant":
                # assistant 可能同时包含自然语言回复和多次工具调用，因此这里返回多行。
                lines.extend(
                    self._render_assistant_message(
                        cast(ChatCompletionAssistantMessageParam, message),
                        yiqi_config,
                        tool_names,
                        trace,
                    )
                )
                continue

            if role == "tool":
                if not trace:
                    continue

                line = self._render_tool_message(
                    cast(ChatCompletionToolMessageParam, message),
                    yiqi_config,
                    tool_names,
                )
                if line:
                    lines.append(line)
                continue

        return "\n".join(lines)

    def _render_system_message(
        self,
        message: ChatCompletionSystemMessageParam,
    ) -> str:
        content = message["content"]
        if not isinstance(content, str):
            content = self._join_text_parts(content)

        return f"system: {content}" if content else ""

    def _render_user_message(
        self,
        message: ChatCompletionUserMessageParam,
        user_config: UserConfig,
    ) -> str:
        content = message["content"]
        if not isinstance(content, str):
            content = "\n".join(item["text"] for item in content if item["type"] == "text")

        return f"{user_config.user_name}: {content}" if content else ""

    def _render_assistant_message(
        self,
        message: ChatCompletionAssistantMessageParam,
        yiqi_config: YiQiConfig,
        tool_names: dict[str, str],
        trace: bool,
    ) -> list[str]:
        lines: list[str] = []
        content = message.get("content")
        if content is None:
            content = ""
        elif not isinstance(content, str):
            content = "\n".join(item["text"] if item["type"] == "text" else item["refusal"] for item in content)

        if content:
            lines.append(f"{yiqi_config.agent_name}: {content}")

        if not trace:
            return lines

        for tool_call in message.get("tool_calls") or []:
            tool_call_id = tool_call["id"]

            if tool_call["type"] == "function":
                function = tool_call["function"]
                tool_name = function["name"]
                arguments = function["arguments"]
            else:
                custom = tool_call["custom"]
                tool_name = custom["name"]
                arguments = custom["input"]

            if tool_call_id:
                tool_names[tool_call_id] = tool_name

            lines.append(f"{yiqi_config.agent_name} -> {tool_name}: " f"{self._stringify_arguments(arguments)}")

        return lines

    def _render_tool_message(
        self,
        message: ChatCompletionToolMessageParam,
        yiqi_config: YiQiConfig,
        tool_names: dict[str, str],
    ) -> str:
        content = message["content"]
        if not isinstance(content, str):
            content = self._join_text_parts(content)

        if not content:
            return ""

        tool_name = tool_names.get(message["tool_call_id"], "tool")
        return f"{tool_name} -> {yiqi_config.agent_name}: {content}"

    @staticmethod
    def _join_text_parts(parts: Iterable[ChatCompletionContentPartTextParam]) -> str:
        return "\n".join(part["text"] for part in parts)

    @staticmethod
    def _stringify_arguments(arguments: str | dict | None) -> str:
        if arguments is None:
            return ""
        if isinstance(arguments, str):
            return arguments
        return json.dumps(arguments, ensure_ascii=False)


message_renderer = MessageRenderer()
