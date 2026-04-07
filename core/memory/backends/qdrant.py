from qdrant_client import QdrantClient
from qdrant_client.conversions.common_types import PointId
from qdrant_client.models import Distance, Filter, PointStruct, VectorParams

from core.utils.logger import logger
from core.schemas.config import QdrantConfig
from core.schemas.memory import Entity


class VectorStore:
    def __init__(self, qdrant_config: QdrantConfig) -> None:
        try:
            self._client = QdrantClient(host=qdrant_config.host, port=qdrant_config.port, check_compatibility=False)
            self._vector_size = qdrant_config.vector_size
            info = self._client.info()
            logger.info(
                f"[Qdrant] Connected to server: host={qdrant_config.host}, port={qdrant_config.port}, info={info}"
            )
        except Exception as e:
            logger.error(
                f"[Qdrant] Failed to connect to server: host={qdrant_config.host}, port={qdrant_config.port}, error={e}"
            )
            raise ConnectionError(
                f"Failed to connect Qdrant server at {qdrant_config.host}:{qdrant_config.port}"
            ) from e

    def create_collection(self, collection_name: str) -> None:
        """
        创建向量集合（若已存在则跳过）。

        Args:
            collection_name (str): 集合名称。
        """
        normalized_collection_name = collection_name.strip()
        if not normalized_collection_name:
            logger.warning("[Create Collection] Empty collection name")
            return

        if self._client.collection_exists(collection_name=normalized_collection_name):
            logger.warning(f"[Create Collection] Collection already exists: name={collection_name}")
            return

        self._client.create_collection(
            collection_name=normalized_collection_name,
            vectors_config=VectorParams(size=self._vector_size, distance=Distance.COSINE),
        )
        logger.debug(f"[Create Collection] Success: name={normalized_collection_name}, vector_size={self._vector_size}")

    def delete_collection(self, collection_name: str) -> None:
        """
        删除向量集合（若不存在则跳过）。

        Args:
            collection_name (str): 集合名称。
        """
        normalized_collection_name = collection_name.strip()
        if not normalized_collection_name:
            logger.warning("[Delete Collection] Empty collection name")
            return

        if not self._client.collection_exists(collection_name=normalized_collection_name):
            logger.warning(f"[Delete Collection] Collection does not exist: name={collection_name}")
            return

        self._client.delete_collection(collection_name=normalized_collection_name)
        logger.debug(f"[Delete Collection] Success: name={normalized_collection_name}")

    def upsert_points(
        self,
        collection_name: str,
        points: list[PointStruct],
    ) -> bool:
        """
        向指定集合插入或更新向量点。

        Args:
            collection_name (str): 集合名称。
            points (list[PointStruct]): 待写入的点数据列表。

        Returns:
            bool: 写入是否成功。
        """
        normalized_collection_name = collection_name.strip()
        if not normalized_collection_name:
            logger.warning("[Upsert Points] Empty collection name")
            return False
        if not points:
            logger.warning(f"[Upsert Points] No points provided: collection={collection_name}")
            return False

        try:
            result = self._client.upsert(collection_name=normalized_collection_name, points=points)
            if result.status != "completed":
                logger.error(f"[Upsert Points] Failed: collection={normalized_collection_name}, status={result.status}")
                return False

            logger.debug(f"[Upsert Points] Success: collection={normalized_collection_name}, count={len(points)}")
            return True
        except Exception as e:
            logger.error(f"[Upsert Points] Exception: collection={normalized_collection_name}, error={e}")
            return False

    def delete_points(
        self,
        collection_name: str,
        points_selector: list[PointId],
    ) -> bool:
        """
        删除指定集合中的向量点。

        Args:
            collection_name (str): 集合名称。
            points_selector (list[PointId]): 待删除点的 ID 列表。

        Returns:
            bool: 删除是否成功。
        """
        normalized_collection_name = collection_name.strip()
        if not normalized_collection_name:
            logger.warning("[Delete Points] Empty collection name")
            return False
        if not points_selector:
            logger.warning(f"[Delete Points] No selector provided: collection={collection_name}")
            return False

        try:
            result = self._client.delete(collection_name=normalized_collection_name, points_selector=points_selector)
            if result.status != "completed":
                logger.error(f"[Delete Points] Failed: collection={normalized_collection_name}, status={result.status}")
                return False

            logger.debug(
                f"[Delete Points] Success: collection={normalized_collection_name}, selector_size={len(points_selector)}"
            )
            return True
        except Exception as e:
            logger.error(f"[Delete Points] Exception: collection={normalized_collection_name}, error={e}")
            return False

    def search(
        self,
        collection_name: str,
        query_vector: list[float],
        filter: Filter | None = None,
        limit: int = 5,
        score_threshold: float | None = None,
    ) -> list[Entity]:
        """
        基于查询向量检索相似实体。

        Args:
            collection_name (str): 集合名称。
            query_vector (list[float]): 查询向量。
            filter (Filter | None): 可选过滤条件。
            limit (int): 返回结果数量上限。
            score_threshold (float | None): 相似度阈值，低于阈值的结果会被过滤。

        Returns:
            list[Entity]: 检索到的实体列表；失败时返回空列表。
        """
        normalized_collection_name = collection_name.strip()
        if not normalized_collection_name:
            logger.warning("[Search] Empty collection name")
            return []
        if not query_vector:
            logger.warning(f"[Search] Empty query vector: collection={normalized_collection_name}")
            return []

        try:
            response = self._client.query_points(
                collection_name=normalized_collection_name,
                query=query_vector,
                query_filter=filter,
                limit=max(1, limit),
                score_threshold=score_threshold,
            )
            results: list[Entity] = []
            for point in response.points:
                if point.payload is None:
                    continue
                try:
                    results.append(
                        Entity(
                            id=str(point.id),
                            name=point.payload["name"],
                            type=point.payload["type"],
                        )
                    )
                except Exception as e:
                    logger.error(f"[Search] Error parsing point payload: collection={normalized_collection_name}, error={e}")
            return results
        except Exception as e:
            logger.error(f"[Search] Exception: collection={normalized_collection_name}, error={e}")
            return []

    def search_ids(
        self,
        collection_name: str,
        query_vector: list[float],
        filter: Filter | None = None,
        limit: int = 5,
        score_threshold: float | None = None,
    ) -> list[str]:
        """
        基于查询向量检索相似点 ID。

        Args:
            collection_name (str): 集合名称。
            query_vector (list[float]): 查询向量。
            filter (Filter | None): 可选过滤条件。
            limit (int): 返回结果数量上限。
            score_threshold (float | None): 相似度阈值，低于阈值的结果会被过滤。

        Returns:
            list[str]: 检索到的点 ID 列表；失败时返回空列表。
        """
        normalized_collection_name = collection_name.strip()
        if not normalized_collection_name:
            logger.warning("[Search IDs] Empty collection name")
            return []
        if not query_vector:
            logger.warning(f"[Search IDs] Empty query vector: collection={normalized_collection_name}")
            return []

        try:
            response = self._client.query_points(
                collection_name=normalized_collection_name,
                query=query_vector,
                query_filter=filter,
                limit=max(1, limit),
                score_threshold=score_threshold,
            )
            return [str(point.id) for point in response.points]
        except Exception as e:
            logger.error(f"[Search IDs] Exception: collection={normalized_collection_name}, error={e}")
            return []
