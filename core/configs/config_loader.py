import json
import os

from pydantic import ValidationError

from core.schemas.config import Config
from core.utils import clock, logger


class ConfigLoader:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ConfigLoader, cls).__new__(cls)
            cls._workspace_path = None
            cls._live_config: Config | None = None
        return cls._instance

    def validate(self, workspace_path: str) -> bool:
        """
        校验工作区目录及配置文件是否存在。

        Args:
            workspace_path (str): 待校验的工作区路径。

        Returns:
            bool: 工作区路径合法且包含 yiqi.json 时返回 True，否则返回 False。
        """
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
        """
        从指定工作区加载配置，并刷新当前运行中的配置快照。

        Args:
            workspace_path (str): 工作区路径。
        """
        self._workspace_path = os.path.expanduser(workspace_path)
        self._load_config()

    def reload(self) -> None:
        """基于当前已记录的工作区路径重新加载配置。"""
        if not self._live_config:
            raise RuntimeError("Config is not loaded")
        self._load_config()

    def _load_config(self) -> None:
        config_file_path = ""
        try:
            if not self._workspace_path:
                raise RuntimeError("Workspace path is not set")

            config_file_path = os.path.join(self._workspace_path, "yiqi.json")
            with open(config_file_path, "r", encoding="utf-8") as f:
                data = json.load(f) or {}

            loaded_config = Config.model_validate(data)
            clock.set_timezone(loaded_config.runtime.timezone)
            self._live_config = loaded_config
            logger.info(
                f"Workspace config loaded: yiqi={loaded_config.yiqi.agent_name}, user={loaded_config.user.user_name}"
            )

        except ValidationError as e:
            raise RuntimeError(f"Invalid config schema at {config_file_path}, {e}") from e
        except Exception as e:
            raise RuntimeError(f"Failed to load config from {config_file_path}, {e}") from e

    def get_snapshot(self) -> Config:
        """
        获取当前配置的深拷贝快照，供调用方安全读取。

        Returns:
            Config: 当前配置的独立副本。
        """
        if not self._live_config:
            raise RuntimeError("Config is not loaded")
        return self._live_config.model_copy(deep=True)

    def get_workspace_path(self) -> str:
        """获取当前工作区绝对路径。"""
        if not self._workspace_path:
            raise RuntimeError("Workspace path is not set")
        return self._workspace_path


config: ConfigLoader = ConfigLoader()
