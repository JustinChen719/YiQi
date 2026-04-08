from pydantic import BaseModel, Field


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
