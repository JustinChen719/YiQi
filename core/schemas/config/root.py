from pydantic import BaseModel, Field

from core.schemas.config.identity import UserConfig, YiQiConfig
from core.schemas.config.infra import InfraConfig
from core.schemas.config.models import ModelConfig
from core.schemas.config.runtime import RuntimeConfig


class Config(BaseModel):
    """顶层工作区配置，负责把 infra、models、yiqi、user、runtime 组织成完整快照。"""

    infra: InfraConfig
    models: ModelConfig
    yiqi: YiQiConfig
    user: UserConfig
    runtime: RuntimeConfig
    create_time: int = Field(..., ge=0)
    update_time: int = Field(..., ge=0)
