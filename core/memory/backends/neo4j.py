import uuid
from datetime import datetime
from neo4j import GraphDatabase

from core.utils import logger
from core.schemas.config import Neo4jConfig
from core.schemas.memory import Fact
from core.schemas.neo4j import NEO4JResult, EntityType, FactType


class GraphStore:
    def __init__(self, neo4j_config: Neo4jConfig) -> None:
        try:
            self._driver = GraphDatabase.driver(
                neo4j_config.uri,
                auth=(neo4j_config.user, neo4j_config.password),
            )
            self._driver.verify_connectivity()
            logger.info(f"[Neo4j] Connected to server: uri={neo4j_config.uri}")

            logger.info("[Neo4j] Initializing relationship types...")
            with self._driver.session() as session:
                for fact_type in FactType:
                    cypher = f"""
                    CREATE (a:_InitRelType)
                    CREATE (b:_InitRelType)
                    CREATE (a)-[r:`{fact_type.value}`]->(b)
                    DELETE r, a, b
                    """
                    session.run(cypher).consume()
            logger.info(f"[Neo4j] Successfully initialized {len(FactType)} relationship types.")

        except Exception as e:
            logger.error(f"[Neo4j] Initialization failed: uri={neo4j_config.uri}, error={e}")
            raise

    def create_fact(
        self,
        fact: str,
        fact_type: FactType,
        entity_a: str,
        entity_a_type: EntityType,
        entity_b: str,
        entity_b_type: EntityType,
    ) -> NEO4JResult | None:
        """
        创建一个新的事实节点，连接两个实体节点。

        Args:
            fact (str): 事实的文本内容。
            fact_type (FactType): 事实的类型。
            entity_a (str): 实体A的名称。
            entity_a_type (EntityType): 实体A的类型。
            entity_b (str): 实体B的名称。
            entity_b_type (EntityType): 实体B的类型。

        Returns:
            NEO4JResult | None: 包含新创建的事实ID、实体A ID和实体B ID的结果，或None表示失败。
        """
        normalized_fact = fact.strip()
        normalized_entity_a = entity_a.strip()
        normalized_entity_b = entity_b.strip()
        if not normalized_fact or not normalized_entity_a or not normalized_entity_b:
            logger.warning("[Create Fact] Empty fact or entity name")
            return None

        cypher = f"""
        MERGE (a:`{entity_a_type.value}` {{entity: $entity_a}})
        MERGE (b:`{entity_b_type.value}` {{entity: $entity_b}})
        MERGE (a)-[r:`{fact_type.value}`]->(b)
        SET r.id = $fact_id,
            r.fact = $fact,
            r.update_time = $update_time,
            a.id = $entity_a_id,
            b.id = $entity_b_id
        RETURN r.id as id,
               a.id as entity_a_id,
               b.id as entity_b_id
        """

        entity_a_id = self._generate_entity_id(entity_a_type, entity_a)
        entity_b_id = self._generate_entity_id(entity_b_type, entity_b)
        fact_id = self._generate_fact_id(fact_type, entity_a_id, entity_b_id)
        parameters = {
            "fact_id": fact_id,
            "entity_a": normalized_entity_a,
            "entity_a_id": entity_a_id,
            "entity_b": normalized_entity_b,
            "entity_b_id": entity_b_id,
            "fact": normalized_fact,
            "update_time": int(datetime.now().timestamp()),
        }

        try:
            with self._driver.session() as session:
                result = session.run(cypher, parameters)
                record = result.single()
                if record:
                    logger.debug(f"[Create Fact] Success: id={record['id']}")
                    return NEO4JResult(
                        fact_id=record["id"],
                        entity_a_id=record["entity_a_id"],
                        entity_b_id=record["entity_b_id"],
                    )
                logger.warning("[Create Fact] Failed: no record returned")
                return None
        except Exception as e:
            logger.error(f"[Create Fact] Exception: error={e}")
            return None

    def update_fact(
        self,
        fact_id: str,
        fact: str,
        fact_type: FactType,
        entity_a: str,
        entity_a_type: EntityType,
        entity_b: str,
        entity_b_type: EntityType,
    ) -> NEO4JResult | None:
        """
        更新现有的事实节点。

        Args:
            fact_id (str): 要更新的事实ID。
            fact (str): 新的事实文本内容。
            fact_type (FactType): 事实的类型。
            entity_a (str): 实体A的名称。
            entity_a_type (EntityType): 实体A的类型。
            entity_b (str): 实体B的名称。
            entity_b_type (EntityType): 实体B的类型。

        Returns:
            NEO4JResult | None: 包含更新后的事实ID、实体A ID和实体B ID的结果，或None表示失败。
        """
        normalized_fact_id = fact_id.strip()
        normalized_fact = fact.strip()
        normalized_entity_a = entity_a.strip()
        normalized_entity_b = entity_b.strip()
        if not normalized_fact_id or not normalized_fact or not normalized_entity_a or not normalized_entity_b:
            logger.warning("[Update Fact] Empty fact_id, fact, or entity name")
            return None

        cypher = f"""
        MATCH (a:`{entity_a_type.value}` {{entity: $entity_a}})-[r:`{fact_type.value}`]->(b:`{entity_b_type.value}` {{entity: $entity_b}})
        WHERE r.id = $id
        SET r.fact = $fact,
            r.update_time = $update_time
        RETURN r.id as id,
               a.id as entity_a_id,
               b.id as entity_b_id
        """

        parameters = {
            "id": normalized_fact_id,
            "entity_a": normalized_entity_a,
            "entity_b": normalized_entity_b,
            "fact": normalized_fact,
            "update_time": int(datetime.now().timestamp()),
        }

        try:
            with self._driver.session() as session:
                result = session.run(cypher, parameters)
                record = result.single()
                if record:
                    logger.debug(f"[Update Fact] Success: id={record['id']}")
                    return NEO4JResult(
                        fact_id=record["id"],
                        entity_a_id=record["entity_a_id"],
                        entity_b_id=record["entity_b_id"],
                    )
                logger.warning(f"[Update Fact] Failed: id={fact_id}, not found or no change")
                return None
        except Exception as e:
            logger.error(f"[Update Fact] Exception: id={fact_id}, error={e}")
            return None

    def delete_fact(
        self,
        fact_id: str,
        fact_type: FactType,
        entity_a: str,
        entity_a_type: EntityType,
        entity_b: str,
        entity_b_type: EntityType,
    ) -> NEO4JResult | None:
        """
        删除指定的事实节点。

        Args:
            fact_id (str): 要删除的事实ID。
            fact_type (FactType): 事实的类型。
            entity_a (str): 实体A的名称。
            entity_a_type (EntityType): 实体A的类型。
            entity_b (str): 实体B的名称。
            entity_b_type (EntityType): 实体B的类型。

        Returns:
            NEO4JResult | None: 包含被删除的事实ID、实体A ID和实体B ID的结果，或None表示失败。
        """
        normalized_fact_id = fact_id.strip()
        normalized_entity_a = entity_a.strip()
        normalized_entity_b = entity_b.strip()
        if not normalized_fact_id or not normalized_entity_a or not normalized_entity_b:
            logger.warning("[Delete Fact] Empty fact_id or entity name")
            return None

        cypher = f"""
        MATCH (a:`{entity_a_type.value}` {{entity: $entity_a}})-[r:`{fact_type.value}`]->(b:`{entity_b_type.value}` {{entity: $entity_b}})
        WHERE r.id = $id
        WITH r, a, b, r.id as id, a.id as entity_a_id, b.id as entity_b_id
        DELETE r
        RETURN id as id,
               entity_a_id as entity_a_id,
               entity_b_id as entity_b_id
        """

        parameters = {
            "id": normalized_fact_id,
            "entity_a": normalized_entity_a,
            "entity_b": normalized_entity_b,
        }

        try:
            with self._driver.session() as session:
                result = session.run(cypher, parameters)
                record = result.single()
                if record:
                    logger.debug(f"[Delete Fact] Success: id={record['id']}")
                    return NEO4JResult(
                        fact_id=record["id"],
                        entity_a_id=record["entity_a_id"],
                        entity_b_id=record["entity_b_id"],
                    )
                logger.warning(f"[Delete Fact] Failed: id={fact_id}, not found")
                return None
        except Exception as e:
            logger.error(f"[Delete Fact] Exception: id={fact_id}, error={e}")
            return None

    def _generate_fact_id(self, fact_type: FactType, entity_a_id: str, entity_b_id: str) -> str:
        key = f"{fact_type.value}-{entity_a_id}-{entity_b_id}"
        fact_id = uuid.uuid5(uuid.NAMESPACE_DNS, key)
        return str(fact_id)

    def _generate_entity_id(self, entity_type: EntityType, entity: str) -> str:
        key = f"{entity_type.value}-{entity.strip()}"
        entity_id = uuid.uuid5(uuid.NAMESPACE_DNS, key)
        return str(entity_id)

    def search(
        self,
        fact_id: str | None,
        fact: str | None,
        fact_type: FactType,
        entity_a: str,
        entity_a_type: EntityType,
        entity_b: str,
        entity_b_type: EntityType,
    ) -> list[Fact]:
        """
        根据条件搜索事实。

        检索策略：
        本函数采用联合检索（UNION）策略，查找指定实体作为主体（Source）发出的所有事实。
        1. 若指定了 `entity_a`，查找 `(entity_a)-[关系]->(任意 entity_b_type 节点)`。
        2. 若指定了 `entity_b`，查找 `(entity_b)-[关系]->(任意 entity_a_type 节点)`。
        3. 结果为上述两者的并集。如果指定了 `fact_id`，则仅返回 ID 匹配的事实。

        Args:
            fact_id (str | None): 事实ID，如果为None则忽略。
            fact (str): 事实内容。
            fact_type (FactType): 事实的类型。
            entity_a (str): 实体A的名称。
            entity_a_type (EntityType): 实体A的类型。
            entity_b (str): 实体B的名称。
            entity_b_type (EntityType): 实体B的类型。

        Returns:
            list[Fact]: 搜索到的事实列表。
        """
        cypher = f"""
        MATCH (a:`{entity_a_type.value}` {{entity: $entity_a}})-[r:`{fact_type.value}`]->(b:`{entity_b_type.value}`)
        WHERE $entity_a <> "" AND ($fact_id IS NULL OR r.id = $fact_id)
        RETURN r.id as id,
               r.fact as fact,
               a.entity as entity_a,
               b.entity as entity_b,
               type(r) as fact_type,
               head(labels(a)) as entity_a_type,
               head(labels(b)) as entity_b_type
        UNION
        MATCH (a:`{entity_a_type.value}`)<-[r:`{fact_type.value}`]-(b:`{entity_b_type.value}` {{entity: $entity_b}})
        WHERE $entity_b <> "" AND ($fact_id IS NULL OR r.id = $fact_id)
        RETURN r.id as id,
               r.fact as fact,
               a.entity as entity_a,
               b.entity as entity_b,
               type(r) as fact_type,
               head(labels(a)) as entity_a_type,
               head(labels(b)) as entity_b_type
        """

        normalized_entity_a = entity_a.strip()
        normalized_entity_b = entity_b.strip()
        parameters = {
            "fact_id": fact_id,
            "entity_a": normalized_entity_a,
            "entity_b": normalized_entity_b,
        }

        try:
            with self._driver.session() as session:
                result = session.run(cypher, parameters)
                retrieved_facts = []
                for record in result:
                    try:
                        retrieved_facts.append(Fact.from_flat_payload(record.data()))
                    except Exception as e:
                        logger.error(f"[Search] Error parsing record: error={e}")
                # logger.debug(f"[Search] Success: count={len(retrieved_facts)}")
                return retrieved_facts
        except Exception as e:
            logger.error(f"[Search] Exception: error={e}")
            return []

    def search_by_fact_ids(self, fact_ids: list[str]) -> list[Fact]:
        """
        按事实 ID 批量检索。

        检索策略：
        本函数仅根据传入的 `fact_ids` 精确匹配图中的关系 ID。
        不做关系类型过滤，不做实体过滤，也不做数量截断。

        Args:
            fact_ids (list[str]): 待检索的事实 ID 列表。空字符串会被忽略。

        Returns:
            list[Fact]: 命中的事实列表；如果没有有效 ID 或检索失败，则返回空列表。
        """
        valid_fact_ids = [fact_id.strip() for fact_id in fact_ids if fact_id and fact_id.strip()]
        if not valid_fact_ids:
            return []

        cypher = """
        MATCH (a)-[r]->(b)
        WHERE r.id IN $fact_ids
        RETURN r.id as id,
               r.fact as fact,
               a.entity as entity_a,
               b.entity as entity_b,
               type(r) as fact_type,
               head(labels(a)) as entity_a_type,
               head(labels(b)) as entity_b_type
        """
        try:
            with self._driver.session() as session:
                result = session.run(cypher, {"fact_ids": valid_fact_ids})
                facts: list[Fact] = []
                for record in result:
                    try:
                        facts.append(Fact.from_flat_payload(record.data()))
                    except Exception as e:
                        logger.error(f"[Search By Fact IDs] Error parsing record: error={e}")
                return facts
        except Exception as e:
            logger.error(f"[Search By Fact IDs] Exception: error={e}")
            return []

    def search_neighbors(
        self,
        entities: list[tuple[str, EntityType]],
        limit: int = 5,
    ) -> list[Fact]:
        """
        基于种子实体做一跳邻域检索（双向）。

        检索策略：
        对每个实体执行一次一跳邻域搜索：
        1. 若实体命中关系起点，则检索 `(entity)-[关系]->(邻居)`。
        2. 若实体命中关系终点，则检索 `(邻居)-[关系]->(entity)`。
        3. 每个实体按关系更新时间倒序返回，单个实体最多返回 `limit` 条。
        4. 多个实体的结果会按事实 ID 去重后合并返回。

        Args:
            entities (list[tuple[str, EntityType]]): 种子实体列表，每项为 `(实体名, 实体类型)`。
            limit (int): 每个种子实体返回的邻域事实数量上限。

        Returns:
            list[Fact]: 命中的邻域事实列表；如果没有有效实体或检索失败，则返回空列表。
        """
        if not entities:
            return []

        facts_map: dict[str, Fact] = {}
        cypher = """
        MATCH (a)-[r]->(b)
        WHERE (
            (a.entity = $seed_name AND $seed_type IN labels(a))
            OR
            (b.entity = $seed_name AND $seed_type IN labels(b))
        )
        RETURN r.id as id,
               r.fact as fact,
               a.entity as entity_a,
               b.entity as entity_b,
               type(r) as fact_type,
               head(labels(a)) as entity_a_type,
               head(labels(b)) as entity_b_type,
               coalesce(r.update_time, 0) as update_time
        ORDER BY update_time DESC
        LIMIT $limit
        """

        for seed_name, seed_type in entities:
            normalized_seed_name = seed_name.strip()
            if not normalized_seed_name:
                continue
            try:
                with self._driver.session() as session:
                    result = session.run(
                        query=cypher,
                        parameters={
                            "seed_name": normalized_seed_name,
                            "seed_type": seed_type.value,
                            "limit": max(1, limit),
                        },
                    )
                    for record in result:
                        try:
                            fact = Fact.from_flat_payload(record.data())
                            fact_key = fact.id or (
                                f"{fact.fact_type.value}|{fact.entity_a.name}|{fact.entity_b.name}|{fact.fact}"
                            )
                            facts_map[fact_key] = fact
                        except Exception as e:
                            logger.error(f"[Search Neighbors] Error parsing record: error={e}")
            except Exception as e:
                logger.error(f"[Search Neighbors] Exception: seed={seed_name}, error={e}")
        return list(facts_map.values())
