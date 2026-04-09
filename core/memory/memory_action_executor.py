from qdrant_client.models import PointStruct

from core.memory.backends.neo4j import GraphStore
from core.memory.backends.qdrant import VectorStore
from core.model import EmbeddingModel
from core.schemas.memory import Action, ActionType, EntityType, Fact
from core.utils import logger


class MemoryActionExecutor:
    def __init__(
        self,
        vector_store: VectorStore,
        graph_store: GraphStore,
        embedding_model: EmbeddingModel,
        fact_collection_name: str,
        entity_collection_name: str,
    ):
        self._vector_store = vector_store
        self._graph_store = graph_store
        self._embedding_model = embedding_model
        self.fact_collection_name = fact_collection_name
        self.entity_collection_name = entity_collection_name

    def execute(self, actions: list[Action]) -> None:
        """
        执行记忆更新操作
        """
        for action in actions:
            try:
                if action.type in [ActionType.UPDATE, ActionType.DELETE] and not action.fact_id:
                    logger.warning(f"mem_exec.skip missing_fact_id type={action.type.value} fact={action.fact}")
                    continue
                logger.debug(f"mem_exec.run type={action.type.value} fact={action.fact}")
                if action.type == ActionType.ADD:
                    self._handle_add_action(action)
                elif action.type == ActionType.UPDATE:
                    self._handle_update_action(action)
                elif action.type == ActionType.DELETE:
                    self._handle_delete_action(action)
                elif action.type == ActionType.IGNORE:
                    # ignore 不落库。
                    continue
                else:
                    logger.warning(f"mem_exec.skip unknown_type={action.type} fact={action.fact}")
            except Exception as e:
                logger.error(f"mem_exec.fail action={action} type={type(e).__name__} error={e}")

    def _handle_add_action(self, action: Action) -> None:
        if not action.fact.strip() or not action.entity_a.strip() or not action.entity_b.strip():
            raise ValueError(f"Fact and entity names must be non-empty for action {action}")
        embeddings = self._embedding_model.generate([action.fact, action.entity_a, action.entity_b])
        fact_embedding = embeddings[0]
        entity_a_embedding = embeddings[1]
        entity_b_embedding = embeddings[2]

        # 先写图，再写 fact 向量。
        neo4j_result = self._graph_store.create_fact(
            fact=action.fact,
            fact_type=action.fact_type,
            entity_a=action.entity_a,
            entity_a_type=action.entity_a_type,
            entity_b=action.entity_b,
            entity_b_type=action.entity_b_type,
        )
        if not neo4j_result:
            raise RuntimeError(f"Failed to create fact {action.fact}")

        qdrant_result = self._vector_store.upsert_points(
            collection_name=self.fact_collection_name,
            points=[
                PointStruct(
                    id=neo4j_result.fact_id,
                    vector=fact_embedding,
                    payload={"fact": action.fact},
                )
            ],
        )
        if not qdrant_result:
            raise RuntimeError(f"Failed to upsert fact {action.fact} to Qdrant")

        # 再写 entity 向量。
        self._upsert_entity_vector(
            entity_id=neo4j_result.entity_a_id,
            entity_name=action.entity_a,
            entity_type=action.entity_a_type,
            entity_embedding=entity_a_embedding,
        )
        self._upsert_entity_vector(
            entity_id=neo4j_result.entity_b_id,
            entity_name=action.entity_b,
            entity_type=action.entity_b_type,
            entity_embedding=entity_b_embedding,
        )

    def _handle_update_action(self, action: Action) -> None:
        if not action.fact_id:
            raise ValueError(f"Fact ID is required for update action {action}")
        if not action.fact.strip() or not action.entity_a.strip() or not action.entity_b.strip():
            raise ValueError(f"Fact and entity names must be non-empty for action {action}")

        existing_facts = self._graph_store.search_by_fact_ids([action.fact_id])
        existing_fact = existing_facts[0] if existing_facts else None
        if existing_fact is None:
            raise RuntimeError(f"Failed to load existing fact {action.fact_id} for update action {action}")

        if not self._is_same_edge(existing_fact, action):
            self._handle_delete_action(
                Action(
                    type=ActionType.DELETE,
                    fact_id=existing_fact.id,
                    fact_type=existing_fact.fact_type,
                    entity_a=existing_fact.entity_a.name,
                    entity_a_type=existing_fact.entity_a.type,
                    entity_b=existing_fact.entity_b.name,
                    entity_b_type=existing_fact.entity_b.type,
                    fact=existing_fact.fact,
                    old_fact=existing_fact.fact,
                )
            )
            self._handle_add_action(action)
            return

        fact_embedding = self._embedding_model.generate([action.fact])[0]

        # 更新图和 fact 向量。
        neo4j_result = self._graph_store.update_fact(
            fact_id=action.fact_id,
            fact=action.fact,
            fact_type=action.fact_type,
            entity_a=action.entity_a,
            entity_a_type=action.entity_a_type,
            entity_b=action.entity_b,
            entity_b_type=action.entity_b_type,
        )
        if not neo4j_result:
            raise RuntimeError(f"Failed to update fact {action.fact}")

        qdrant_result = self._vector_store.upsert_points(
            collection_name=self.fact_collection_name,
            points=[
                PointStruct(
                    id=neo4j_result.fact_id,
                    vector=fact_embedding,
                    payload={"fact": action.fact},
                )
            ],
        )
        if not qdrant_result:
            raise RuntimeError(f"Failed to upsert fact {action.fact} to Qdrant")

    def _handle_delete_action(self, action: Action) -> None:
        # 先删图关系。
        if not action.fact_id:
            raise ValueError(f"Fact ID is required for delete action {action}")
        neo4j_result = self._graph_store.delete_fact(
            fact_id=action.fact_id,
            fact_type=action.fact_type,
            entity_a=action.entity_a,
            entity_a_type=action.entity_a_type,
            entity_b=action.entity_b,
            entity_b_type=action.entity_b_type,
        )
        if not neo4j_result:
            raise RuntimeError(f"Failed to delete fact {action.fact}")

        # 再删 fact 向量。
        qdrant_result = self._vector_store.delete_points(
            collection_name=self.fact_collection_name,
            points_selector=[neo4j_result.fact_id],
        )
        if not qdrant_result:
            raise RuntimeError(f"Failed to delete fact {action.fact} from Qdrant")

    def _upsert_entity_vector(
        self,
        entity_id: str,
        entity_name: str,
        entity_type: EntityType,
        entity_embedding: list[float],
    ) -> None:
        qdrant_result = self._vector_store.upsert_points(
            collection_name=self.entity_collection_name,
            points=[
                PointStruct(
                    id=entity_id,
                    vector=entity_embedding,
                    payload={
                        "name": entity_name,
                        "type": entity_type.value,
                    },
                )
            ],
        )
        if not qdrant_result:
            raise RuntimeError(f"Failed to upsert entity {entity_name} to Qdrant")

    @staticmethod
    def _is_same_edge(existing_fact: Fact, action: Action) -> bool:
        return (
            existing_fact.fact_type == action.fact_type
            and existing_fact.entity_a.name == action.entity_a
            and existing_fact.entity_a.type == action.entity_a_type
            and existing_fact.entity_b.name == action.entity_b
            and existing_fact.entity_b.type == action.entity_b_type
        )
