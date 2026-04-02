from core.utils import logger, time
from core.schemas.neo4j import EntityType, FactType
from core.schemas.memory import Action, Fact, Entity
from core.memory.memory_action_executor import MemoryActionExecutor
from core.memory.backends.qdrant import VectorStore
from core.memory.backends.neo4j import GraphStore
from core.model import ReasoningModel, EmbeddingModel
from core.schemas.config import UserConfig, YiQiConfig
from core.configs.prompts.long_term_memory import (
    build_memory_extraction_system_prompt,
    build_memory_extraction_user_prompt,
    build_update_memory_system_prompt,
    build_update_memory_user_prompt,
)


class LongTermMemory:
    def __init__(
        self,
        vector_store: VectorStore,
        graph_store: GraphStore,
        reasoning_model: ReasoningModel,
        embedding_model: EmbeddingModel,
        yiqi_config: YiQiConfig,
        user_config: UserConfig,
    ):
        self._vector_store = vector_store
        self._graph_store = graph_store
        self._reasoning_model = reasoning_model
        self._embedding_model = embedding_model
        self._yiqi_config = yiqi_config
        self._user_config = user_config

        # 确保collection存在
        agent_id = yiqi_config.agent_id
        self.fact_collection_name = f"{agent_id}_facts"
        self.entity_collection_name = f"{agent_id}_entities"
        self._vector_store.create_collection(collection_name=self.fact_collection_name)
        self._vector_store.create_collection(collection_name=self.entity_collection_name)

        self._action_executor = MemoryActionExecutor(
            vector_store=vector_store,
            graph_store=graph_store,
            embedding_model=embedding_model,
            fact_collection_name=self.fact_collection_name,
            entity_collection_name=self.entity_collection_name,
        )

    def extract_facts(
        self,
        conversation_text: str,
        user_input: str,
    ) -> tuple[list[Fact], list[str], list[str]]:
        """
        使用固定的 extraction system/user prompt 组合，从对话上下文中提取结构化事实。

        `conversation_text` 作为最近对话上下文传入 user prompt，
        `user_input` 作为当前用户输入传入 user prompt。
        当前函数只消费模型返回中的 `facts` 字段，并转换为 `Fact` 对象列表。

        【耗时任务】提取事实

        Args:
            conversation_text (str): 渲染后的最近对话文本，用于提供必要的上下文和指代消解信息。
            user_input (str): 当前用户输入，作为本轮事实提取的主要分析目标。

        Returns:
            list[Fact]: 提取到的结构化事实列表；若提取失败或无结果则返回空列表。
        """
        facts: list[Fact] = []
        entity_keywords: list[str] = []
        fact_keywords: list[str] = []
        try:
            conversation_text = conversation_text.strip()
            if not conversation_text:
                return facts, entity_keywords, fact_keywords

            system_prompt = build_memory_extraction_system_prompt(
                agent_name=self._yiqi_config.agent_name,
                user_name=self._user_config.user_name,
                entity_type_intro=EntityType.get_intro(),
                fact_type_intro=FactType.get_intro(),
                current_time=time.now_str(),
            )
            extraction_user_prompt = build_memory_extraction_user_prompt(
                recent_conversation_text=conversation_text,
                current_user_input_text=user_input,
            )
            response_json = self._reasoning_model.generate_json(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": extraction_user_prompt},
                ],
                enable_thinking=False,
            )
            for fact in response_json.get("facts", []):
                facts.append(Fact.from_flat_payload(fact))
            entity_keywords = response_json.get("entity_keywords", [])
            fact_keywords = response_json.get("fact_keywords", [])
        except Exception as e:
            logger.error(f"Error extracting facts: {e}")
            return [], [], []

        return facts, entity_keywords, fact_keywords

    def add(self, facts: list[Fact]) -> None:
        """
        根据已提取的事实更新长期记忆。

        - 【耗时任务】生成 embeddings
        - 【耗时任务】更新长期记忆

        Args:
            facts (list[Fact]): 本轮统一提取出的结构化事实列表。
        """
        if not facts:
            logger.debug("No facts provided for long-term memory add")
            return

        # 检索相关实体和事实
        related_existing_entities: dict[str, Entity] = {}
        related_existing_facts: dict[str, Fact] = {}
        logger.debug(f"Extracted facts: {facts}")
        for extracted_fact in facts:
            embeddings = self._embedding_model.generate([extracted_fact.entity_a.name, extracted_fact.entity_b.name])
            entity_a_embedding = embeddings[0]
            entity_b_embedding = embeddings[1]
            related_entities_a = self._vector_store.search(
                collection_name=self.entity_collection_name,
                query_vector=entity_a_embedding,
                score_threshold=0.75,
            )
            related_entities_b = self._vector_store.search(
                collection_name=self.entity_collection_name,
                query_vector=entity_b_embedding,
                score_threshold=0.75,
            )
            logger.debug(
                f"Retrieved related entities A （{extracted_fact.entity_a.name}）: {len(related_entities_a)}, {related_entities_a}"
            )
            logger.debug(
                f"Retrieved related entities B （{extracted_fact.entity_b.name}）: {len(related_entities_b)}, {related_entities_b}"
            )

            for entity in related_entities_a + related_entities_b:
                related_existing_entities[str(entity.id)] = entity

            for related_entity_a in related_entities_a:
                for related_entity_b in related_entities_b:
                    if related_entity_a.name == related_entity_b.name:
                        continue

                    retrieved_facts = self._graph_store.search(
                        fact_id=None,
                        fact=None,
                        fact_type=extracted_fact.fact_type,
                        entity_a=related_entity_a.name,
                        entity_a_type=related_entity_a.type,
                        entity_b=related_entity_b.name,
                        entity_b_type=related_entity_b.type,
                    )
                    related_existing_facts.update({fact.id: fact for fact in retrieved_facts if fact.id})

                    logger.debug(
                        f"Retrieved related facts between A （{related_entity_a.name}） and B （{related_entity_b.name}）: {len(retrieved_facts)}, {retrieved_facts}"
                    )

        # 事实id映射，缓解大模型幻觉
        related_existing_facts_id_map: list[str] = []
        related_existing_facts_mapped: list[Fact] = []
        for i, fact in enumerate(related_existing_facts.values()):
            if fact.id:
                related_existing_facts_id_map.append(fact.id)
                fact_copy = Fact(**fact.model_dump())
                fact_copy.id = str(i)
                related_existing_facts_mapped.append(fact_copy)

        update_memory_actions: list[Action] = self._get_update_memory_actions(
            existing_entities=list(related_existing_entities.values()),
            existing_facts=related_existing_facts_mapped,
            extracted_facts=facts,
        )
        valid_update_memory_actions: list[Action] = []
        for action in update_memory_actions:
            if not action.fact_id:
                valid_update_memory_actions.append(action)
                continue

            try:
                fact_index = int(action.fact_id)
                if fact_index < 0:
                    raise ValueError("fact_id must be non-negative")
                action.fact_id = related_existing_facts_id_map[fact_index]
                valid_update_memory_actions.append(action)
            except (TypeError, ValueError, IndexError) as e:
                logger.warning(f"Skip invalid action fact_id={action.fact_id}: {e}")

        if not valid_update_memory_actions:
            logger.debug("No valid update memory actions after fact_id mapping")
            return

        self._action_executor.execute(actions=valid_update_memory_actions)

    def _get_update_memory_actions(
        self,
        existing_entities: list[Entity],
        existing_facts: list[Fact],
        extracted_facts: list[Fact],
    ) -> list[Action]:
        try:
            update_system_prompt = build_update_memory_system_prompt(
                entity_type_intro=EntityType.get_intro(),
                fact_type_intro=FactType.get_intro(),
                current_time=time.now_str(),
            )

            current_graph_lines = [f"- [ID: {fact.id}] {fact}" for fact in existing_facts]
            current_graph_state_text = "\n".join(current_graph_lines) if current_graph_lines else "No existing edges."
            existing_entity_lines: list[str] = []
            for existing_entity in existing_entities:
                entity_name = existing_entity.name.strip()
                if entity_name:
                    existing_entity_lines.append(f"- {existing_entity.type.value} | name={entity_name}")
            existing_entity_instances_text = (
                "\n".join(existing_entity_lines) if existing_entity_lines else "No existing entity instances."
            )
            extracted_fact_lines = [f"- {fact}" for fact in extracted_facts]
            new_extracted_facts_text = (
                "\n".join(extracted_fact_lines) if extracted_fact_lines else "No new facts extracted."
            )

            update_user_prompt = build_update_memory_user_prompt(
                current_graph_state_text=current_graph_state_text,
                existing_entity_instances_text=existing_entity_instances_text,
                new_extracted_facts_text=new_extracted_facts_text,
            )

            update_response_json = self._reasoning_model.generate_json(
                messages=[
                    {"role": "system", "content": update_system_prompt},
                    {"role": "user", "content": update_user_prompt},
                ],
                enable_thinking=False,
            )
            parsed_actions: list[Action] = []
            for action_json in update_response_json["actions"]:
                try:
                    parsed_actions.append(Action(**action_json))
                except Exception as e:
                    logger.error(f"Error parsing update memory action {action_json}: {e}")
        except Exception as e:
            logger.error(f"Error getting update memory actions: {e}")
            return []

        return parsed_actions

    def recall(
        self,
        entity_keywords: list[str],
        fact_keywords: list[str],
        *,
        max_entity_keywords: int = 3,
        max_fact_keywords: int = 3,
        max_entity_search_results: int = 3,
        max_fact_search_results: int = 3,
        max_neighbor_facts: int = 5,
    ) -> list[Fact]:
        """
        回忆相关记忆

        - 【耗时任务】提取召回关键词
        - 【耗时任务】生成 embeddings
        - 【耗时任务】检索向量数据库
        - 【耗时任务】检索图数据库

        Args:
            query (str): 查询语句
            recent_conversation_text (str): 当前对话文本（渲染后的纯文本）
            max_entity_keywords (int): 实体关键词上限
            max_fact_keywords (int): 事实关键词上限
            max_entity_search_results (int): 实体向量检索结果上限
            max_fact_search_results (int): 事实向量检索结果上限
            max_neighbor_facts (int): 实体邻域事实返回上限

        Returns:
            list[Fact]: 回忆结果
        """
        entity_keywords = entity_keywords[: max(0, max_entity_keywords)]
        fact_keywords = fact_keywords[: max(0, max_fact_keywords)]
        if not entity_keywords and not fact_keywords:
            logger.debug("No recall keywords")
            return []
        logger.debug(
            "Recall keyword extraction complete: "
            f"entity_keyword_count={len(entity_keywords)}, "
            f"fact_keyword_count={len(fact_keywords)}, "
            f"entity_keywords={entity_keywords}, "
            f"fact_keywords={fact_keywords}"
        )

        # 2. 多策略搜索
        entity_results: list[Fact] = []
        fact_results: list[Fact] = []
        entity_score_threshold = 0.72
        fact_score_threshold = 0.72

        # 2.1 通过实体关键词检索邻居实体和事实
        if entity_keywords:
            try:
                entity_embeddings = self._embedding_model.generate(entity_keywords)
            except Exception as e:
                logger.error(f"Error generating entity recall embeddings: {e}")
                entity_embeddings = []
            logger.debug(
                "Entity recall embeddings generated: "
                f"keyword_count={len(entity_keywords)}, "
                f"embedding_count={len(entity_embeddings)}"
            )

            matched_entities_map: dict[str, Entity] = {}
            for embedding in entity_embeddings:
                retrieved_entities = self._vector_store.search(
                    collection_name=self.entity_collection_name,
                    query_vector=embedding,
                    limit=max(1, max_entity_search_results),
                    score_threshold=entity_score_threshold,
                )
                for entity in retrieved_entities:
                    matched_entities_map[f"{entity.name}|{entity.type.value}"] = entity

            matched_entities = list(matched_entities_map.values())[: max(1, max_entity_search_results)]
            logger.debug(
                "Entity recall vector search complete: "
                f"matched_entity_count={len(matched_entities)}, "
                f"matched_entities={matched_entities}"
            )
            if matched_entities:
                entity_results = self._graph_store.search_neighbors(
                    entities=[(entity.name, entity.type) for entity in matched_entities],
                    limit=max(1, max_neighbor_facts),
                )
                logger.debug("Entity recall neighbor lookup complete: " f"entity_result_count={len(entity_results)}")

        # 2.2 通过事实关键词检索已有的相关事实以及其关联实体
        if fact_keywords:
            try:
                fact_embeddings = self._embedding_model.generate(fact_keywords)
            except Exception as e:
                logger.error(f"Error generating fact recall embeddings: {e}")
                fact_embeddings = []
            logger.debug(
                "Fact recall embeddings generated: "
                f"keyword_count={len(fact_keywords)}, "
                f"embedding_count={len(fact_embeddings)}"
            )

            fact_ids: list[str] = []
            for embedding in fact_embeddings:
                for fact_id in self._vector_store.search_ids(
                    collection_name=self.fact_collection_name,
                    query_vector=embedding,
                    limit=max(1, max_fact_search_results),
                    score_threshold=fact_score_threshold,
                ):
                    if fact_id not in fact_ids:
                        fact_ids.append(fact_id)
            logger.debug(
                "Fact recall vector search complete: " f"fact_id_count={len(fact_ids)}, " f"fact_ids={fact_ids}"
            )

            if fact_ids:
                fact_results = self._graph_store.search_by_fact_ids(fact_ids=fact_ids)
                logger.debug("Fact recall graph lookup complete: " f"fact_result_count={len(fact_results)}")

        # 3 合并结果
        merged_results: list[Fact] = []
        seen_fact_keys: set[str] = set()
        for fact in [*entity_results, *fact_results]:
            fact_key = fact.id or f"{fact.fact_type.value}|{fact.entity_a.name}|{fact.entity_b.name}|{fact.fact}"
            if fact_key in seen_fact_keys:
                continue
            seen_fact_keys.add(fact_key)
            merged_results.append(fact)

        logger.debug(
            "Recall merge complete: "
            f"entity_result_count={len(entity_results)}, "
            f"fact_result_count={len(fact_results)}, "
            f"merged_result_count={len(merged_results)}"
        )

        return merged_results
