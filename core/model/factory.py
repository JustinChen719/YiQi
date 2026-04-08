from dataclasses import dataclass

from core.utils import logger
from core.model import ChatModel, ReasoningModel, EmbeddingModel, RerankerModel
from core.schemas.config import ModelConfig


@dataclass
class ModelRuntimeBundle:
    chat_model: ChatModel
    reasoning_model: ReasoningModel
    embedding_model: EmbeddingModel
    reranker_model: RerankerModel


class ModelFactory:
    _instance = None

    def __new__(cls) -> "ModelFactory":
        if cls._instance is None:
            cls._instance = super(ModelFactory, cls).__new__(cls)
        return cls._instance

    @classmethod
    def create(cls, model_config: ModelConfig) -> ModelRuntimeBundle:
        cls()
        logger.info("Loading model factory")
        models = ModelRuntimeBundle(
            chat_model=ChatModel.from_config(model_config.chat_model),
            reasoning_model=ReasoningModel.from_config(model_config.reasoning_model),
            embedding_model=EmbeddingModel.from_config(model_config.embedding_model),
            reranker_model=RerankerModel.from_config(model_config.reranker_model),
        )
        logger.info("Model factory loaded")
        return models
