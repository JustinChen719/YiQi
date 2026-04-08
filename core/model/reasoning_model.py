import json
from typing import Any, TypeVar
from openai.types.chat import ChatCompletion, ChatCompletionMessageParam
from pydantic import BaseModel, ValidationError

from core.schemas.config import ModelItemConfig
from core.model.base_message_model import BaseMessageModel
from core.utils.logger import logger

SchemaType = TypeVar("SchemaType", bound=BaseModel)


class ReasoningModel(BaseMessageModel):
    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str,
        timeout: int = 60,
        retries: int = 3,
    ) -> None:
        super().__init__(
            name=name,
            base_url=base_url,
            api_key=api_key,
            enable_thinking=True,
            timeout=timeout,
            retries=retries,
        )

    @classmethod
    def from_config(cls, config: ModelItemConfig) -> "ReasoningModel":
        return cls(
            name=config.name,
            base_url=config.base_url,
            api_key=config.api_key,
        )

    def generate_json(
        self,
        messages: list[ChatCompletionMessageParam],
        enable_thinking: bool | None = None,
    ) -> dict[str, Any]:
        """
        生成[非流式]JSON响应。

        Args:
            messages (list[ChatCompletionMessageParam]): 输入给模型的消息列表。

        Returns:
            dict[str, Any]: 解析后的JSON响应内容。
        """
        response: ChatCompletion = self._generate(
            messages=messages,
            stream=False,
            enable_thinking=enable_thinking,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content
        if not content:
            raise ValueError(f"Empty JSON response content: {response}")
        try:
            json_content = json.loads(content)
            if response.usage:
                self._add_usage(
                    input_tokens=response.usage.prompt_tokens,
                    output_tokens=response.usage.completion_tokens,
                )
            else:
                logger.warning(f"No usage info in response: {response}")
            return json_content
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON response content: {content}") from e

    def generate_typed(
        self,
        messages: list[ChatCompletionMessageParam],
        schema: type[SchemaType],
        enable_thinking: bool | None = None,
    ) -> SchemaType:
        json_content = self.generate_json(messages=messages, enable_thinking=enable_thinking)
        try:
            return schema.model_validate(json_content)
        except ValidationError as e:
            compact_errors = e.errors(include_context=False, include_input=False, include_url=False)[:3]
            logger.error(
                "Structured response validation failed: "
                f"schema={schema.__name__}, "
                f"message_count={len(messages)}, "
                f"json_keys={list(json_content.keys()) if isinstance(json_content, dict) else type(json_content).__name__}, "
                f"sample_errors={compact_errors}"
            )
            raise ValueError(f"Invalid structured response for {schema.__name__}: {compact_errors}") from e
