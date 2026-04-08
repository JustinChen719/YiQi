from dataclasses import dataclass

from core.utils import logger
from core.memory.short_term_memory import ShortTermMemory
from core.memory.long_term_memory import LongTermMemory
from core.memory.backends.qdrant import VectorStore
from core.memory.backends.neo4j import GraphStore
from core.model import ReasoningModel, EmbeddingModel
from core.schemas.config import QdrantConfig, Neo4jConfig, RuntimeConfig, UserConfig, YiQiConfig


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
        runtime_config: RuntimeConfig,
        yiqi_config: YiQiConfig,
        user_config: UserConfig,
    ) -> MemoryRuntimeBundle:
        cls()
        logger.info("memory.factory.load.start")
        backends = cls._create_backends(
            qdrant_config=qdrant_config,
            neo4j_config=neo4j_config,
        )
        memory = cls._create_from_backends(
            reasoning_model=reasoning_model,
            embedding_model=embedding_model,
            vector_store=backends.vector_store,
            graph_store=backends.graph_store,
            runtime_config=runtime_config,
            yiqi_config=yiqi_config,
            user_config=user_config,
        )
        logger.info("memory.factory.load.done")
        return memory

    @classmethod
    def _create_backends(
        cls,
        qdrant_config: QdrantConfig,
        neo4j_config: Neo4jConfig,
    ) -> MemoryBackendBundle:
        cls()
        logger.info("memory.factory.backends.start")
        backends = MemoryBackendBundle(
            vector_store=VectorStore(qdrant_config),
            graph_store=GraphStore(neo4j_config),
        )
        logger.info("memory.factory.backends.done")
        return backends

    @classmethod
    def _create_from_backends(
        cls,
        reasoning_model: ReasoningModel,
        embedding_model: EmbeddingModel,
        vector_store: VectorStore,
        graph_store: GraphStore,
        runtime_config: RuntimeConfig,
        yiqi_config: YiQiConfig,
        user_config: UserConfig,
    ) -> MemoryRuntimeBundle:
        cls()
        logger.info("memory.factory.runtime.start")
        short_term_memory = ShortTermMemory(
            max_message_size=runtime_config.short_term_max_message_size,
            context_rounds=runtime_config.short_term_context_rounds,
            compact_rounds=runtime_config.short_term_compact_rounds,
            reasoning_model=reasoning_model,
        )
        long_term_memory = LongTermMemory(
            vector_store=vector_store,
            graph_store=graph_store,
            reasoning_model=reasoning_model,
            embedding_model=embedding_model,
            reflection_interval_turns=runtime_config.memory_curator_reflection_interval_turns,
            pending_flush_threshold=runtime_config.memory_curator_pending_flush_threshold,
            yiqi_config=yiqi_config,
            user_config=user_config,
        )
        logger.info("memory.factory.runtime.done")
        return MemoryRuntimeBundle(
            short_term_memory=short_term_memory,
            long_term_memory=long_term_memory,
        )
