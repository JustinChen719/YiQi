from pydantic import BaseModel, Field


class QdrantConfig(BaseModel):
    host: str = Field("localhost", description="Qdrant Host")
    port: int = Field(6333, description="Qdrant Port")
    vector_size: int = Field(4096, description="Qdrant Vector Size")


class Neo4jConfig(BaseModel):
    uri: str = Field("bolt://localhost:7687", description="Neo4j URI")
    user: str = Field(..., description="Neo4j User")
    password: str = Field(..., description="Neo4j Password")


class InfraConfig(BaseModel):
    qdrant: QdrantConfig
    neo4j: Neo4jConfig


class ModelItemConfig(BaseModel):
    name: str = Field(..., description="Model Name")
    base_url: str = Field(..., description="API Base URL")
    api_key: str = Field(..., description="API Key")
    embedding_vector_size: int | None = Field(None, description="Embedding Vector Size")
    reranker_top_n: int | None = Field(None, description="Reranker Top N")


class ModelConfig(BaseModel):
    chat_model: ModelItemConfig
    reasoning_model: ModelItemConfig
    embedding_model: ModelItemConfig
    reranker_model: ModelItemConfig


class YiQiConfig(BaseModel):
    agent_name: str = Field(..., description="Agent Name")
    agent_id: str = Field(..., description="Agent ID")
    create_time: int = Field(..., description="Create Time")


class UserConfig(BaseModel):
    user_name: str = Field(..., description="User Name")
    user_id: str = Field(..., description="User ID")


class RuntimeConfig(BaseModel):
    timezone: str = Field("Asia/Shanghai", description="Timezone, e.g. Asia/Shanghai")


class Config(BaseModel):
    infra: InfraConfig
    models: ModelConfig
    yiqi: YiQiConfig
    user: UserConfig
    runtime: RuntimeConfig
    create_time: int
    update_time: int
