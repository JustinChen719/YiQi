from core.model.base_message_model import BaseMessageModel
from core.schemas.config import ModelItemConfig


class ChatModel(BaseMessageModel):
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
            enable_thinking=False,
            timeout=timeout,
            retries=retries,
        )

    @classmethod
    def from_config(cls, config: ModelItemConfig) -> "ChatModel":
        return cls(
            name=config.name,
            base_url=config.base_url,
            api_key=config.api_key,
        )
