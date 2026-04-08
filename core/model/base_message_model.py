from typing import Generator, Literal, overload
from openai import Omit, Stream
from openai.types.chat import ChatCompletion, ChatCompletionChunk, ChatCompletionMessageParam
from openai.types.chat.completion_create_params import ResponseFormat

from core.model.base import BaseModel
from core.utils.logger import logger


class BaseMessageModel(BaseModel):
    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str,
        enable_thinking: bool,
        timeout: int = 60,
        retries: int = 3,
    ) -> None:
        super().__init__(name, base_url, api_key, timeout, retries)
        self._enable_thinking = enable_thinking

    def generate(
        self,
        messages: list[ChatCompletionMessageParam],
        enable_thinking: bool | None = None,
    ) -> ChatCompletion:
        """
        生成[非流式]消息响应。

        Args:
            messages (list[ChatCompletionMessageParam]): 输入给模型的消息列表。

        Returns:
            ChatCompletion: 模型返回的完整响应结果。
        """
        response: ChatCompletion = self._generate(
            messages=messages,
            stream=False,
            enable_thinking=enable_thinking,
        )

        if response.usage:
            self._add_usage(
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
            )
        else:
            logger.warning(f"No usage info in response: {response}")

        return response

    def generate_stream(
        self,
        messages: list[ChatCompletionMessageParam],
        enable_thinking: bool | None = None,
    ) -> Generator[ChatCompletionChunk, None, None]:
        """
        生成[流式]消息响应。

        Args:
            messages (list[ChatCompletionMessageParam]): 输入给模型的消息列表。

        Returns:
            Generator[ChatCompletionChunk, None, None]: 按块返回的流式响应生成器。
        """
        response: Stream[ChatCompletionChunk] = self._generate(
            messages=messages,
            stream=True,
            enable_thinking=enable_thinking,
        )

        input_token = 0
        output_token = 0
        has_usage = False
        try:
            for chunk in response:
                if chunk.usage:
                    has_usage = True
                    input_token = max(input_token, chunk.usage.prompt_tokens or 0)
                    output_token = max(output_token, chunk.usage.completion_tokens or 0)
                yield chunk
        finally:
            if has_usage:
                self._add_usage(
                    input_tokens=input_token,
                    output_tokens=output_token,
                )

    @overload
    def _generate(
        self,
        messages: list[ChatCompletionMessageParam],
        stream: Literal[False],
        enable_thinking: bool | None = None,
        response_format: ResponseFormat | Omit = Omit(),
    ) -> ChatCompletion: ...

    @overload
    def _generate(
        self,
        messages: list[ChatCompletionMessageParam],
        stream: Literal[True],
        enable_thinking: bool | None = None,
        response_format: ResponseFormat | Omit = Omit(),
    ) -> Stream[ChatCompletionChunk]: ...

    def _generate(
        self,
        messages: list[ChatCompletionMessageParam],
        stream: bool,
        enable_thinking: bool | None = None,
        response_format: ResponseFormat | Omit = Omit(),
    ) -> ChatCompletion | Stream[ChatCompletionChunk]:
        last_error: Exception | None = None
        for i in range(self.retries):
            try:
                return self._client.chat.completions.create(
                    model=self.name,
                    messages=messages,
                    stream=stream,
                    stream_options={"include_usage": True} if stream else None,
                    extra_body={
                        "enable_thinking": enable_thinking if enable_thinking is not None else self._enable_thinking
                    },
                    response_format=response_format,
                )
            except Exception as e:
                last_error = e
                logger.warning(f"[retry:{i+1}/{self.retries}] {self.name} error: {e}")
        if last_error is None:
            raise RuntimeError(f"{self.name} failed after {self.retries} retries")
        raise RuntimeError(f"{self.name} failed after {self.retries} retries") from last_error
