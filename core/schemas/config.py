from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import BaseModel, Field, field_validator, model_validator


class QdrantConfig(BaseModel):
    """Qdrant 连接配置，只负责向量存储服务本身的地址与集合维度参数。"""

    host: str = Field("localhost", min_length=1, description="Qdrant Host")
    port: int = Field(6333, ge=1, le=65535, description="Qdrant Port")
    vector_size: int = Field(4096, gt=0, description="Qdrant Vector Size")


class Neo4jConfig(BaseModel):
    """Neo4j 连接配置，只负责图数据库的连接地址与认证信息。"""

    uri: str = Field("bolt://localhost:7687", min_length=1, description="Neo4j URI")
    user: str = Field(..., min_length=1, description="Neo4j User")
    password: str = Field(..., min_length=1, description="Neo4j Password")


class InfraConfig(BaseModel):
    """基础设施配置，统一收拢外部依赖服务的连接信息。"""

    qdrant: QdrantConfig
    neo4j: Neo4jConfig


class ModelItemConfig(BaseModel):
    """单个模型的调用配置，描述模型名、接口地址和鉴权信息。"""

    name: str = Field(..., min_length=1, description="Model Name")
    base_url: str = Field(..., min_length=1, description="API Base URL")
    api_key: str = Field(..., min_length=1, description="API Key")
    embedding_vector_size: int | None = Field(None, gt=0, description="Embedding Vector Size")
    reranker_top_n: int | None = Field(None, gt=0, description="Reranker Top N")


class ModelConfig(BaseModel):
    """模型配置集合，负责声明对话、推理、向量化和重排四类模型。"""

    chat_model: ModelItemConfig
    reasoning_model: ModelItemConfig
    embedding_model: ModelItemConfig
    reranker_model: ModelItemConfig


class YiQiConfig(BaseModel):
    """YiQi 自身身份配置，描述 agent 的名字、稳定 ID 与创建时间。"""

    agent_name: str = Field(..., min_length=1, description="Agent Name")
    agent_id: str = Field(..., min_length=1, description="Agent ID")
    create_time: int = Field(..., ge=0, description="Create Time")


class UserConfig(BaseModel):
    """用户身份配置，描述当前服务默认面向的用户是谁。"""

    user_name: str = Field(..., min_length=1, description="User Name")
    user_id: str = Field(..., min_length=1, description="User ID")


class RuntimeConfig(BaseModel):
    """运行时配置，承载当前进程启动后会直接使用的本地运行参数。"""

    host: str = Field("127.0.0.1", min_length=1, description="Gateway Host")
    port: int = Field(17170, ge=1, le=65535, description="Gateway Port")
    task_scheduler_max_workers: int = Field(4, ge=1, description="Task Scheduler Max Workers")
    embedding_cache_max_entries: int = Field(2000, ge=1, description="Embedding Cache Max Entries")
    embedding_cache_cleanup_threshold: int = Field(3000, ge=1, description="Embedding Cache Cleanup Threshold")
    timezone: str = Field("Asia/Shanghai", min_length=1, description="Timezone, e.g. Asia/Shanghai")

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as e:
            raise ValueError(f"Invalid timezone: {value}") from e
        return value

    @model_validator(mode="after")
    def validate_embedding_cache_thresholds(self) -> "RuntimeConfig":
        if self.embedding_cache_cleanup_threshold < self.embedding_cache_max_entries:
            raise ValueError(
                "embedding_cache_cleanup_threshold must be greater than or equal to embedding_cache_max_entries"
            )
        return self


class Config(BaseModel):
    """顶层工作区配置，负责把 infra、models、yiqi、user、runtime 组织成完整快照。"""

    infra: InfraConfig
    models: ModelConfig
    yiqi: YiQiConfig
    user: UserConfig
    runtime: RuntimeConfig
    create_time: int = Field(..., ge=0)
    update_time: int = Field(..., ge=0)
