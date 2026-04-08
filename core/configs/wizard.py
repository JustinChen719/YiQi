import hashlib
import json
import os
import time
from dataclasses import dataclass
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

        runtime_host = Prompt.ask("Runtime host", default="127.0.0.1", show_default=True).strip() or "127.0.0.1"
        runtime_port = int(Prompt.ask("Runtime port", default="17170", show_default=True).strip())
        task_scheduler_max_workers = int(
            Prompt.ask("Task scheduler max workers", default="4", show_default=True).strip()
        )
        short_term_max_message_size = int(
            Prompt.ask("Short-term max message size", default="128", show_default=True).strip()
        )
        short_term_context_rounds = int(Prompt.ask("Short-term context rounds", default="8", show_default=True).strip())
        short_term_compact_rounds = int(Prompt.ask("Short-term compact rounds", default="12", show_default=True).strip())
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
        customize_infra = Confirm.ask("Customize infra config?", default=False)
        customize_models = Confirm.ask("Customize models config?", default=False)

        infra = self._build_infra_config(customize=customize_infra)
        models = self._build_models_config(customize=customize_models)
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

    def _build_infra_config(self, *, customize: bool) -> dict:
        qdrant_host = "localhost"
        qdrant_port = 6333
        qdrant_vector_size = 1536
        neo4j_uri = "bolt://localhost:7687"
        neo4j_user = "neo4j"
        neo4j_password = "your_neo4j_password"

        if customize:
            qdrant_host = Prompt.ask("Qdrant host", default=qdrant_host, show_default=True).strip() or qdrant_host
            qdrant_port = int(Prompt.ask("Qdrant port", default=str(qdrant_port), show_default=True).strip())
            qdrant_vector_size = int(
                Prompt.ask("Qdrant vector size", default=str(qdrant_vector_size), show_default=True).strip()
            )
            neo4j_uri = Prompt.ask("Neo4j uri", default=neo4j_uri, show_default=True).strip() or neo4j_uri
            neo4j_user = Prompt.ask("Neo4j user", default=neo4j_user, show_default=True).strip() or neo4j_user
            neo4j_password = (
                Prompt.ask("Neo4j password", default=neo4j_password, show_default=True).strip() or neo4j_password
            )

        return {
            "qdrant": {
                "host": qdrant_host,
                "port": qdrant_port,
                "vector_size": qdrant_vector_size,
            },
            "neo4j": {
                "uri": neo4j_uri,
                "user": neo4j_user,
                "password": neo4j_password,
            },
        }

    def _build_models_config(self, *, customize: bool) -> dict:
        chat_model = {
            "name": "deepseek-chat",
            "base_url": "https://api.deepseek.com/v1",
            "api_key": "sk-...",
        }
        reasoning_model = {
            "name": "deepseek-reasoner",
            "base_url": "https://api.deepseek.com/v1",
            "api_key": "sk-...",
        }
        embedding_model = {
            "name": "text-embedding-3-small",
            "base_url": "https://api.openai.com/v1",
            "api_key": "sk-...",
            "embedding_vector_size": 1536,
        }
        reranker_model = {
            "name": "jina-reranker-v2-base-multilingual",
            "base_url": "https://api.jina.ai/v1",
            "api_key": "jina_...",
            "reranker_top_n": 5,
        }

        if customize:
            chat_model = self._build_model_item("chat_model", chat_model)
            reasoning_model = self._build_model_item("reasoning_model", reasoning_model)
            embedding_model = self._build_model_item(
                "embedding_model",
                embedding_model,
                extra_key="embedding_vector_size",
                extra_label="embedding vector size",
            )
            reranker_model = self._build_model_item(
                "reranker_model",
                reranker_model,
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
        extra_key: str = "",
        extra_label: str = "",
    ) -> dict[str, Any]:
        name = Prompt.ask(f"{model_key} name", default=str(defaults["name"]), show_default=True).strip()
        base_url = Prompt.ask(f"{model_key} base_url", default=str(defaults["base_url"]), show_default=True).strip()
        api_key = Prompt.ask(f"{model_key} api_key", default=str(defaults["api_key"]), show_default=True).strip()

        item: dict[str, Any] = {
            "name": name or str(defaults["name"]),
            "base_url": base_url or str(defaults["base_url"]),
            "api_key": api_key or str(defaults["api_key"]),
        }

        if extra_key:
            default_extra = defaults[extra_key]
            extra_value = Prompt.ask(
                f"{model_key} {extra_label}",
                default=str(default_extra),
                show_default=True,
            ).strip()
            item[extra_key] = int(extra_value or str(default_extra))
        return item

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
