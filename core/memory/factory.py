from dataclasses import dataclass

from core.utils import logger
from core.memory.short_term_memory import ShortTermMemory
from core.memory.long_term_memory import LongTermMemory
from core.memory.backends.qdrant import VectorStore
from core.memory.backends.neo4j import GraphStore
from core.model import ReasoningModel, EmbeddingModel
from core.schemas.config import QdrantConfig, Neo4jConfig, UserConfig, YiQiConfig


@dataclass
class MemoryBackendBundle:
    vector_store: VectorStore
    graph_store: GraphStore


@dataclass
class MemoryRuntimeBundle:
    short_term_memory: ShortTermMemory
    long_term_memory: LongTermMemory


class MemoryFactory:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(MemoryFactory, cls).__new__(cls)
        return cls._instance

    @classmethod
    def create(
        cls,
        reasoning_model: ReasoningModel,
        embedding_model: EmbeddingModel,
        qdrant_config: QdrantConfig,
        neo4j_config: Neo4jConfig,
        yiqi_config: YiQiConfig,
        user_config: UserConfig,
    ) -> MemoryRuntimeBundle:
        cls()
        logger.info("Loading memory factory")
        backends = cls._create_backends(
            qdrant_config=qdrant_config,
            neo4j_config=neo4j_config,
        )
        memory = cls._create_from_backends(
            reasoning_model=reasoning_model,
            embedding_model=embedding_model,
            vector_store=backends.vector_store,
            graph_store=backends.graph_store,
            yiqi_config=yiqi_config,
            user_config=user_config,
        )
        logger.info("Memory factory loaded")
        return memory

    @classmethod
    def _create_backends(
        cls,
        qdrant_config: QdrantConfig,
        neo4j_config: Neo4jConfig,
    ) -> MemoryBackendBundle:
        cls()
        logger.info("Loading memory backend factory")
        backends = MemoryBackendBundle(
            vector_store=VectorStore(qdrant_config),
            graph_store=GraphStore(neo4j_config),
        )
        logger.info("Memory backend factory loaded")
        return backends

    @classmethod
    def _create_from_backends(
        cls,
        reasoning_model: ReasoningModel,
        embedding_model: EmbeddingModel,
        vector_store: VectorStore,
        graph_store: GraphStore,
        yiqi_config: YiQiConfig,
        user_config: UserConfig,
    ) -> MemoryRuntimeBundle:
        cls()
        logger.info("Loading memory service factory")
        short_term_memory = ShortTermMemory(
            max_message_size=128,
            context_rounds=8,
            compact_rounds=12,
            reasoning_model=reasoning_model,
        )
        long_term_memory = LongTermMemory(
            vector_store=vector_store,
            graph_store=graph_store,
            reasoning_model=reasoning_model,
            embedding_model=embedding_model,
            yiqi_config=yiqi_config,
            user_config=user_config,
        )
        logger.info("Memory service factory loaded")
        return MemoryRuntimeBundle(
            short_term_memory=short_term_memory,
            long_term_memory=long_term_memory,
        )
