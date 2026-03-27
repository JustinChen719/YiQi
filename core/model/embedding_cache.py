import json
import os
import sqlite3
from threading import Lock

from core.configs import config
from core.utils import hash


class EmbeddingCache:
    DB_FILENAME = "embedding_cache.sqlite3"

    def __init__(
        self,
        model_name: str,
        vector_size: int,
    ) -> None:
        workspace_path = config.get_workspace_path()
        runtime_config = config.get_snapshot().runtime
        self._db_path = os.path.join(workspace_path, self.DB_FILENAME)
        self._model_name = model_name
        self._vector_size = vector_size
        self._max_entries = runtime_config.embedding_cache_max_entries
        self._cleanup_threshold = runtime_config.embedding_cache_cleanup_threshold
        self._lock = Lock()

        os.makedirs(os.path.dirname(self._db_path), exist_ok=True)
        with sqlite3.connect(self._db_path) as connection:
            connection.execute(
                """
                    CREATE TABLE IF NOT EXISTS embedding_cache (
                        cache_key TEXT PRIMARY KEY,
                        text TEXT NOT NULL,
                        model_name TEXT NOT NULL,
                        vector_size INTEGER NOT NULL,
                        embedding TEXT NOT NULL,
                        access_order INTEGER NOT NULL
                    )
                    """
            )
            connection.commit()

    def get(self, text: str) -> list[float] | None:
        """
        读取单条文本的缓存，并在命中时刷新 LRU 顺序。

        Args:
            text (str): 待查询文本。

        Returns:
            list[float] | None: 命中时返回 embedding，否则返回 None。
        """
        cached_embeddings = self.get_many([text])
        return cached_embeddings.get(text)

    def get_many(self, texts: list[str]) -> dict[str, list[float]]:
        """
        批量读取文本缓存，并刷新所有命中项的 LRU 顺序。

        Args:
            texts (list[str]): 待查询文本列表。

        Returns:
            dict[str, list[float]]: 命中的文本与 embedding 映射。
        """
        if not texts:
            return {}

        cached_embeddings: dict[str, list[float]] = {}
        access_order_updates: list[tuple[int, str]] = []
        with self._lock:
            with sqlite3.connect(self._db_path) as connection:
                for text in texts:
                    cache_key = self._build_cache_key(text)
                    row = connection.execute(
                        """
                        SELECT embedding
                        FROM embedding_cache
                        WHERE cache_key = ?
                        """,
                        (cache_key,),
                    ).fetchone()
                    if row is None:
                        continue
                    cached_embeddings[text] = list(json.loads(row[0]))
                    access_order_updates.append((self._next_access_order(connection), cache_key))

                if access_order_updates:
                    connection.executemany(
                        """
                        UPDATE embedding_cache
                        SET access_order = ?
                        WHERE cache_key = ?
                        """,
                        access_order_updates,
                    )
                    connection.commit()
        return cached_embeddings

    def set(self, text: str, embedding: list[float]) -> None:
        """
        写入单条文本的 embedding。

        Args:
            text (str): 原始文本。
            embedding (list[float]): 文本对应的向量。
        """
        with self._lock:
            with sqlite3.connect(self._db_path) as connection:
                access_order = self._next_access_order(connection)
                connection.execute(
                    """
                    INSERT INTO embedding_cache (
                        cache_key,
                        text,
                        model_name,
                        vector_size,
                        embedding,
                        access_order
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        embedding = excluded.embedding,
                        access_order = excluded.access_order
                    """,
                    (
                        self._build_cache_key(text),
                        text,
                        self._model_name,
                        self._vector_size,
                        json.dumps(embedding, ensure_ascii=False),
                        access_order,
                    ),
                )
                connection.commit()

    def set_many(self, embedding_map: dict[str, list[float]]) -> None:
        """
        批量写入 embedding。

        Args:
            embedding_map (dict[str, list[float]]): 文本到 embedding 的映射。
        """
        if not embedding_map:
            return

        with self._lock:
            with sqlite3.connect(self._db_path) as connection:
                rows: list[tuple[str, str, str, int, str, int]] = []
                for text, embedding in embedding_map.items():
                    rows.append(
                        (
                            self._build_cache_key(text),
                            text,
                            self._model_name,
                            self._vector_size,
                            json.dumps(embedding, ensure_ascii=False),
                            self._next_access_order(connection),
                        )
                    )
                connection.executemany(
                    """
                    INSERT INTO embedding_cache (
                        cache_key,
                        text,
                        model_name,
                        vector_size,
                        embedding,
                        access_order
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(cache_key) DO UPDATE SET
                        embedding = excluded.embedding,
                        access_order = excluded.access_order
                    """,
                    rows,
                )
                connection.commit()

    def cleanup(self) -> int:
        """
        当缓存总量超过清理阈值时，按 LRU 规则清理到目标上限。

        Returns:
            int: 本次清理删除的记录数。
        """
        with self._lock:
            with sqlite3.connect(self._db_path) as connection:
                row = connection.execute(
                    """
                    SELECT COUNT(*)
                    FROM embedding_cache
                    """
                ).fetchone()
                total_count = 0 if row is None else int(row[0])
                if total_count <= self._cleanup_threshold:
                    return 0
                deleted_count = total_count - self._max_entries
                connection.execute(
                    """
                    DELETE FROM embedding_cache
                    WHERE cache_key IN (
                        SELECT cache_key
                        FROM embedding_cache
                        ORDER BY access_order ASC
                        LIMIT ?
                    )
                    """,
                    (deleted_count,),
                )
                connection.commit()
                return deleted_count

    def _build_cache_key(self, text: str) -> str:
        raw_key = f"{self._model_name}|{self._vector_size}|{text}"
        return hash.md5(raw_key)

    def _next_access_order(self, connection: sqlite3.Connection) -> int:
        row = connection.execute(
            """
            SELECT COALESCE(MAX(access_order), 0)
            FROM embedding_cache
            """
        ).fetchone()
        current_order = 0 if row is None else int(row[0])
        return current_order + 1
