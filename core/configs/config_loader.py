import os
import json

from core.utils import logger, time
from core.schemas.config import (
    Config,
    InfraConfig,
    ModelConfig,
    Neo4jConfig,
    QdrantConfig,
    RuntimeConfig,
    UserConfig,
    YiQiConfig,
)


class ConfigLoader:
    _instance = None

    infra: InfraConfig
    models: ModelConfig
    yiqi: YiQiConfig
    user: UserConfig
    runtime: RuntimeConfig

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ConfigLoader, cls).__new__(cls)
            cls._workspace_path = None
            cls._live_config: Config | None = None
        return cls._instance

    def validate(self, workspace_path: str) -> bool:
        try:
            workspace_path = os.path.expanduser(workspace_path)
            if not os.path.isdir(workspace_path):
                raise FileNotFoundError(f"Workspace not found at {workspace_path}")

            config_file_path = os.path.join(workspace_path, "yiqi.json")
            if not os.path.isfile(config_file_path):
                raise FileNotFoundError(f"Config file not found at {config_file_path}")
        except Exception as e:
            logger.error(e)
            return False
        return True

    def load(self, workspace_path: str) -> None:
        self._workspace_path = os.path.expanduser(workspace_path)
        self._load_config()

    def reload(self) -> None:
        if not self._live_config:
            raise RuntimeError("Config is not loaded")
        self._load_config()

    def get_snapshot(self) -> Config:
        if not self._live_config:
            raise RuntimeError("Config is not loaded")
        return self._live_config.model_copy(deep=True)

    def get_live(self) -> Config:
        if not self._live_config:
            raise RuntimeError("Config is not loaded")
        return self._live_config.model_copy(deep=True)

    def _load_config(self) -> None:
        try:
            if not self._workspace_path:
                raise RuntimeError("Workspace path is not set")

            config_file_path = os.path.join(self._workspace_path, "yiqi.json")
            with open(config_file_path, "r", encoding="utf-8") as f:
                data = json.load(f) or {}
                self._validate_sections(data)

            workspace = Config.model_validate(data)
            self.infra = workspace.infra
            self.models = workspace.models
            self.yiqi = workspace.yiqi
            self.user = workspace.user
            self.runtime = workspace.runtime
            time.set_timezone(self.runtime.timezone)

            self._live_config = workspace.model_copy(deep=True)
            logger.info(f"Workspace config loaded: yiqi={self.yiqi.agent_name}, user={self.user.user_name}")

        except Exception as e:
            raise RuntimeError(f"Failed to load config from {config_file_path}, {e}")

    def _validate_sections(self, data: dict) -> None:
        required_sections = ["infra", "models", "yiqi", "user", "runtime"]
        missing_sections = [key for key in required_sections if key not in data]
        if missing_sections:
            raise ValueError(f"Missing config sections: {', '.join(missing_sections)}")
        for key in required_sections:
            if not isinstance(data.get(key), dict):
                raise TypeError(f"Config section '{key}' must be a mapping")


config: ConfigLoader = ConfigLoader()
