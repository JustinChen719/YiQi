from pydantic import BaseModel, Field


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
