from pathlib import Path

from core.configs import config
from core.configs.prompts.chat import (
    DEFAULT_AGENT_CONTEXT_MARKDOWN,
    DEFAULT_AGENT_EXAMPLES_MARKDOWN,
    DEFAULT_AGENT_SOUL_MARKDOWN,
    DEFAULT_AGENT_STYLE_MARKDOWN,
    build_chat_system_prompt,
    build_chat_user_prompt,
)
from core.model.chat_model import ChatModel
from core.schemas.config import UserConfig, YiQiConfig
from core.schemas.interface import GatewayEventChannel, GatewayEventName
from core.utils import event_builder, logger


class ChatModule:
    BOOTSTRAP_DIR_NAME = "bootstrap"

    def __init__(
        self,
        chat_model: ChatModel,
        yiqi_config: YiQiConfig,
        user_config: UserConfig,
    ):
        self._chat_model: ChatModel = chat_model
        self._agent_name: str = yiqi_config.agent_name
        self._user_name: str = user_config.user_name

        self._bootstrap_dir: Path = Path(config.get_workspace_path()) / self.BOOTSTRAP_DIR_NAME
        self._bootstrap_dir.mkdir(parents=True, exist_ok=True)
        bootstrap_defaults: dict[str, str] = {
            "SOUL.md": DEFAULT_AGENT_SOUL_MARKDOWN,
            "STYLE.md": DEFAULT_AGENT_STYLE_MARKDOWN,
            "CONTEXT.md": DEFAULT_AGENT_CONTEXT_MARKDOWN,
            "EXAMPLES.md": DEFAULT_AGENT_EXAMPLES_MARKDOWN,
        }
        bootstrap_texts: dict[str, str] = {}
        for file_name, default_markdown in bootstrap_defaults.items():
            file_path = self._bootstrap_dir / file_name
            if not file_path.exists():
                file_path.write_text(default_markdown + "\n", encoding="utf-8")
                logger.info(f"Initialized bootstrap file: {file_name}")
            bootstrap_texts[file_name] = file_path.read_text(encoding="utf-8").strip()

        self._soul_text: str = bootstrap_texts["SOUL.md"]
        self._style_text: str = bootstrap_texts["STYLE.md"]
        self._context_text: str = bootstrap_texts["CONTEXT.md"]
        self._examples_text: str = bootstrap_texts["EXAMPLES.md"]

        logger.info("Chat module loaded")

    def chat(self, context_text: str):
        system_prompt = build_chat_system_prompt(
            agent_name=self._agent_name,
            user_name=self._user_name,
            soul_text=self._soul_text,
            style_text=self._style_text,
            context_text=self._context_text,
            examples_text=self._examples_text,
        )
        user_prompt = build_chat_user_prompt(context_text=context_text)
        response = self._chat_model.generate_stream(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )
        response_content: str = ""
        for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                delta = chunk.choices[0].delta.content
                response_content += delta
                yield event_builder.build(
                    channel=GatewayEventChannel.CHAT,
                    event=GatewayEventName.CHAT_DELTA,
                    data={"delta": delta},
                )
        yield event_builder.build(
            channel=GatewayEventChannel.CHAT,
            event=GatewayEventName.CHAT_DONE,
            terminal=True,
            data={"response_content": response_content},
        )
        return response_content
