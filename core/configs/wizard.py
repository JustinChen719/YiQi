import hashlib
import json
import os
import time
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm, Prompt

DEFAULT_AGENT_NAME = "YiQi"
DEFAULT_TIMEZONE = "Asia/Shanghai"
DEFAULT_WORKSPACE = "."
INVALID_FILE_CHARS = set('\\/:*?"<>|')


class WorkspaceWizard:
    def __init__(self):
        self._console = Console()

    def run(self, workspace_path: str = DEFAULT_WORKSPACE) -> bool:
        workspace_path = os.path.abspath(os.path.expanduser(workspace_path or DEFAULT_WORKSPACE))
        config_path = os.path.join(workspace_path, "yiqi.json")
        os.makedirs(workspace_path, exist_ok=True)

        self._console.print(
            Panel(
                (
                    "YiQi workspace setup will create or update the workspace config.\n"
                    f"workspace: [bold]{workspace_path}[/bold]\n"
                    f"file: [bold]{config_path}[/bold]"
                ),
                title="YiQi Setup",
                border_style="cyan",
            )
        )

        if os.path.exists(config_path):
            overwrite = Confirm.ask(
                f'Config file already exists: "{config_path}". Overwrite?',
                default=False,
            )
            if not overwrite:
                self._console.print(
                    Panel(
                        f'Config already exists and was not overwritten:\n"{config_path}"',
                        title="Setup Skipped",
                        border_style="yellow",
                    )
                )
                return False

        default_user = os.getenv("USER") or os.getenv("USERNAME") or "user"
        user_name = Prompt.ask("User name", default=default_user, show_default=True).strip()
        while not user_name:
            self._console.print("[bold red]User name cannot be empty.[/bold red]")
            user_name = Prompt.ask("User name", default=default_user, show_default=True).strip()

        agent_name = Prompt.ask("Agent name", default=DEFAULT_AGENT_NAME, show_default=True).strip()
        while True:
            error = self._validate_agent_name(agent_name)
            if not error:
                break
            self._console.print(f"[bold red]{error}[/bold red]")
            agent_name = Prompt.ask("Agent name", default=DEFAULT_AGENT_NAME, show_default=True).strip()

        runtime_host = Prompt.ask("Runtime host", default="0.0.0.0", show_default=True).strip() or "0.0.0.0"
        runtime_port = int(Prompt.ask("Runtime port", default="17170", show_default=True).strip())
        task_scheduler_max_workers = int(
            Prompt.ask("Task scheduler max workers", default="4", show_default=True).strip()
        )
        short_term_max_message_size = int(
            Prompt.ask("Short-term max message size", default="128", show_default=True).strip()
        )
        short_term_context_rounds = int(
            Prompt.ask("Short-term context rounds", default="8", show_default=True).strip()
        )
        short_term_compact_rounds = int(
            Prompt.ask("Short-term compact rounds", default="12", show_default=True).strip()
        )
        memory_curator_reflection_interval_turns = int(
            Prompt.ask("Memory curator reflection interval turns", default="3", show_default=True).strip()
        )
        memory_curator_pending_flush_threshold = int(
            Prompt.ask("Memory curator pending flush threshold", default="24", show_default=True).strip()
        )
        embedding_cache_max_entries = int(
            Prompt.ask("Embedding cache max entries", default="10000", show_default=True).strip()
        )
        embedding_cache_cleanup_threshold = int(
            Prompt.ask("Embedding cache cleanup threshold", default="12000", show_default=True).strip()
        )
        timezone = Prompt.ask("Timezone", default=DEFAULT_TIMEZONE, show_default=True).strip() or DEFAULT_TIMEZONE

        now = int(time.time())
        configure_models = Confirm.ask("Configure models now?", default=True)

        infra = self._build_infra_config()
        models = self._build_models_config(configure_now=configure_models)
        yiqi = self._build_yiqi_config(user_name=user_name, agent_name=agent_name, timestamp=now)
        user = self._build_user_config(user_name=user_name)
        runtime = self._build_runtime_config(
            host=runtime_host,
            port=runtime_port,
            task_scheduler_max_workers=task_scheduler_max_workers,
            short_term_max_message_size=short_term_max_message_size,
            short_term_context_rounds=short_term_context_rounds,
            short_term_compact_rounds=short_term_compact_rounds,
            memory_curator_reflection_interval_turns=memory_curator_reflection_interval_turns,
            memory_curator_pending_flush_threshold=memory_curator_pending_flush_threshold,
            embedding_cache_max_entries=embedding_cache_max_entries,
            embedding_cache_cleanup_threshold=embedding_cache_cleanup_threshold,
            timezone=timezone,
        )
        payload = self._build_workspace_config(
            infra=infra,
            models=models,
            yiqi=yiqi,
            user=user,
            runtime=runtime,
            timestamp=now,
        )

        self._console.print(
            Panel(
                (
                    f"workspace: [bold]{workspace_path}[/bold]\n"
                    f"config: [bold]{config_path}[/bold]\n"
                    f"user_name: [bold]{user_name}[/bold]\n"
                    f"agent_name: [bold]{agent_name}[/bold]\n"
                    f"runtime_host: [bold]{runtime_host}[/bold]\n"
                    f"runtime_port: [bold]{runtime_port}[/bold]\n"
                    f"task_scheduler_max_workers: [bold]{task_scheduler_max_workers}[/bold]\n"
                    f"short_term_max_message_size: [bold]{short_term_max_message_size}[/bold]\n"
                    f"short_term_context_rounds: [bold]{short_term_context_rounds}[/bold]\n"
                    f"short_term_compact_rounds: [bold]{short_term_compact_rounds}[/bold]\n"
                    f"memory_curator_reflection_interval_turns: [bold]{memory_curator_reflection_interval_turns}[/bold]\n"
                    f"memory_curator_pending_flush_threshold: [bold]{memory_curator_pending_flush_threshold}[/bold]\n"
                    f"embedding_cache_max_entries: [bold]{embedding_cache_max_entries}[/bold]\n"
                    f"embedding_cache_cleanup_threshold: [bold]{embedding_cache_cleanup_threshold}[/bold]\n"
                    f"timezone: [bold]{timezone}[/bold]"
                ),
                title="Setup Summary",
                border_style="blue",
            )
        )

        with self._console.status("[bold cyan]Writing workspace config...[/bold cyan]"):
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2, ensure_ascii=False)

        self._console.print(
            Panel(
                ("Workspace initialization complete.\n" f"Config written to [bold]{config_path}[/bold]."),
                title="Setup Complete",
                border_style="green",
            )
        )
        return True

    def _build_infra_config(self) -> dict:
        return {
            "qdrant": {
                "host": "localhost",
                "port": 6333,
                "vector_size": 4096,
            },
            "neo4j": {
                "uri": "bolt://localhost:7687",
                "user": "neo4j",
                "password": "your_neo4j_password",
            },
        }

    def _build_models_config(self, *, configure_now: bool) -> dict:
        chat_model = {
            "name": "Qwen3.5-Plus",
            "base_url": "https://api.openai.com/v1",
            "api_key": "sk-...",
        }
        reasoning_model = {
            "name": "GLM-5.1",
            "base_url": "https://api.openai.com/v1",
            "api_key": "sk-...",
        }
        embedding_model = {
            "name": "Qwen3-Embedding-8B",
            "base_url": "https://api.openai.com/v1",
            "api_key": "sk-...",
            "embedding_vector_size": 4096,
        }
        reranker_model = {
            "name": "Qwen3-Reranker-8B",
            "base_url": "https://api.jina.ai/v1",
            "api_key": "jina_...",
            "reranker_top_n": 10,
        }

        if configure_now:
            last_base_url: str | None = None
            last_api_key: str | None = None

            chat_model, manual_base_url, manual_api_key = self._build_model_item(
                "chat_model",
                chat_model,
                inherited_base_url=last_base_url,
                inherited_api_key=last_api_key,
            )
            if manual_base_url:
                last_base_url = manual_base_url
            if manual_api_key:
                last_api_key = manual_api_key

            reasoning_model, manual_base_url, manual_api_key = self._build_model_item(
                "reasoning_model",
                reasoning_model,
                inherited_base_url=last_base_url,
                inherited_api_key=last_api_key,
            )
            if manual_base_url:
                last_base_url = manual_base_url
            if manual_api_key:
                last_api_key = manual_api_key

            embedding_model, manual_base_url, manual_api_key = self._build_model_item(
                "embedding_model",
                embedding_model,
                inherited_base_url=last_base_url,
                inherited_api_key=last_api_key,
                extra_key="embedding_vector_size",
                extra_label="embedding vector size",
            )
            if manual_base_url:
                last_base_url = manual_base_url
            if manual_api_key:
                last_api_key = manual_api_key

            reranker_model, _, _ = self._build_model_item(
                "reranker_model",
                reranker_model,
                inherited_base_url=last_base_url,
                inherited_api_key=last_api_key,
                extra_key="reranker_top_n",
                extra_label="reranker top n",
            )

        return {
            "chat_model": chat_model,
            "reasoning_model": reasoning_model,
            "embedding_model": embedding_model,
            "reranker_model": reranker_model,
        }

    def _build_model_item(
        self,
        model_key: str,
        defaults: dict[str, Any],
        *,
        inherited_base_url: str | None = None,
        inherited_api_key: str | None = None,
        extra_key: str = "",
        extra_label: str = "",
    ) -> tuple[dict[str, Any], str | None, str | None]:
        name = Prompt.ask(f"{model_key} name", default=str(defaults["name"]), show_default=True).strip()
        default_base_url = inherited_base_url if inherited_base_url else str(defaults["base_url"])
        default_api_key = inherited_api_key if inherited_api_key else str(defaults["api_key"])
        base_url_input = Prompt.ask(f"{model_key} base_url", default=default_base_url, show_default=True).strip()
        api_key_input = Prompt.ask(f"{model_key} api_key", default=default_api_key, show_default=True).strip()
        base_url = base_url_input or default_base_url
        api_key = api_key_input or default_api_key

        item: dict[str, Any] = {
            "name": name or str(defaults["name"]),
            "base_url": base_url,
            "api_key": api_key,
        }

        if extra_key:
            default_extra = defaults[extra_key]
            extra_value = Prompt.ask(
                f"{model_key} {extra_label}",
                default=str(default_extra),
                show_default=True,
            ).strip()
            item[extra_key] = int(extra_value or str(default_extra))
        return item, (base_url_input or None), (api_key_input or None)

    def _build_yiqi_config(self, *, user_name: str, agent_name: str, timestamp: int) -> dict:
        user_id = self._md5(user_name)
        agent_id = self._md5(f"{user_name}-{agent_name}")
        return {
            "agent_name": agent_name or DEFAULT_AGENT_NAME,
            "agent_id": agent_id,
            "create_time": timestamp,
        }

    def _build_user_config(self, *, user_name: str) -> dict:
        return {
            "user_name": user_name,
            "user_id": self._md5(user_name),
        }

    def _build_runtime_config(
        self,
        *,
        host: str,
        port: int,
        task_scheduler_max_workers: int,
        short_term_max_message_size: int,
        short_term_context_rounds: int,
        short_term_compact_rounds: int,
        memory_curator_reflection_interval_turns: int,
        memory_curator_pending_flush_threshold: int,
        embedding_cache_max_entries: int,
        embedding_cache_cleanup_threshold: int,
        timezone: str,
    ) -> dict:
        return {
            "host": host or "127.0.0.1",
            "port": port,
            "task_scheduler_max_workers": task_scheduler_max_workers,
            "short_term_max_message_size": short_term_max_message_size,
            "short_term_context_rounds": short_term_context_rounds,
            "short_term_compact_rounds": short_term_compact_rounds,
            "memory_curator_reflection_interval_turns": memory_curator_reflection_interval_turns,
            "memory_curator_pending_flush_threshold": memory_curator_pending_flush_threshold,
            "embedding_cache_max_entries": embedding_cache_max_entries,
            "embedding_cache_cleanup_threshold": embedding_cache_cleanup_threshold,
            "timezone": timezone or DEFAULT_TIMEZONE,
        }

    def _build_workspace_config(
        self,
        *,
        infra: dict,
        models: dict,
        yiqi: dict,
        user: dict,
        runtime: dict,
        timestamp: int,
    ) -> dict:
        return {
            "infra": infra,
            "models": models,
            "yiqi": yiqi,
            "user": user,
            "runtime": runtime,
            "create_time": timestamp,
            "update_time": timestamp,
        }

    def _validate_agent_name(self, agent_name: str) -> str | None:
        if not agent_name.strip():
            return "Agent name cannot be empty."

        for char in agent_name:
            if char in INVALID_FILE_CHARS:
                return f'Agent name cannot contain "{char}".'

        if agent_name in (".", ".."):
            return 'Agent name cannot be "." or "..".'

        if os.path.sep in agent_name:
            return "Agent name cannot contain path separators."
        if os.path.altsep and os.path.altsep in agent_name:
            return "Agent name cannot contain path separators."

        return None

    def _md5(self, value: str) -> str:
        return hashlib.md5(value.encode("utf-8")).hexdigest()
