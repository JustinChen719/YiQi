from abc import ABC, abstractmethod
from typing import Self
from openai import OpenAI

from core.utils.logger import logger
from core.schemas.config import ModelItemConfig
from core.schemas.model import ModelUsage


class BaseModel(ABC):
    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str,
        timeout: int,
        retries: int,
    ) -> None:
        self.name = name
        self.base_url = base_url
        self.api_key = api_key
        self.timeout = timeout
        self.retries = retries

        self._client = OpenAI(
            base_url=base_url,
            api_key=api_key,
            timeout=timeout,
        )

        self.usage = ModelUsage(
            input_tokens=0,
            output_tokens=0,
            total_tokens=0,
        )

    @classmethod
    @abstractmethod
    def from_config(cls, config: ModelItemConfig) -> Self: ...

    def _add_usage(
        self,
        input_tokens: int,
        output_tokens: int,
        total_tokens: int | None = None,
    ) -> None:
        self.usage.input_tokens += input_tokens
        self.usage.output_tokens += output_tokens
        self.usage.total_tokens += total_tokens if total_tokens is not None else input_tokens + output_tokens

    def print_usage(self) -> None:
        logger.info(f"Model {self.name} usage: {self.usage}")
