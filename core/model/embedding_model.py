from openai.types import CreateEmbeddingResponse

from core.utils.logger import logger
from core.schemas.config import ModelItemConfig
from core.model.base import BaseModel
from core.model.embedding_cache import EmbeddingCache


class EmbeddingModel(BaseModel):
    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str,
        vector_size: int,
        timeout: int = 60,
        retries: int = 3,
    ) -> None:
        super().__init__(name, base_url, api_key, timeout, retries)
        if vector_size <= 0:
            raise ValueError("Embedding vector_size must be greater than 0")

        self.vector_size: int = vector_size
        self._cache = EmbeddingCache(
            model_name=name,
            vector_size=vector_size,
        )

    @classmethod
    def from_config(cls, model_config: ModelItemConfig) -> "EmbeddingModel":
        if model_config.embedding_vector_size is None:
            raise ValueError(f"{model_config.name} embedding_vector_size is None")
        return cls(
            name=model_config.name,
            base_url=model_config.base_url,
            api_key=model_config.api_key,
            vector_size=model_config.embedding_vector_size,
        )

    def generate(self, texts: list[str]) -> list[list[float]]:
        """
        生成文本对应的向量表示。

        Args:
            texts (list[str]): 需要生成向量的输入文本列表。

        Returns:
            list[float]: 模型返回的 embedding 向量列表。
        """
        if not texts:
            return []

        # 建立 "文本 -> 原始位置列表" 索引，后续回填时保证输出顺序与输入严格一致。
        text_positions: dict[str, list[int]] = {}
        for index, text in enumerate(texts):
            text_positions.setdefault(text, []).append(index)

        results: list[list[float] | None] = [None] * len(texts)
        unique_texts = list(text_positions.keys())
        cached_embeddings = self._cache.get_many(unique_texts) if self._cache else {}

        # 缓存优先：先回填命中结果，尽量减少调用外部 embedding API。
        for text, embedding in cached_embeddings.items():
            for index in text_positions[text]:
                results[index] = embedding
            logger.debug(f"Hit cache for '{text}'")

        # 只对未命中的去重文本做一次批量请求，再按位置展开回填。
        missing_texts = [text for text in unique_texts if text not in cached_embeddings]
        if missing_texts:
            response = self._generate(missing_texts)
            model_embeddings = sorted(response.data, key=lambda item: item.index)

            if response.usage:
                self._add_usage(input_tokens=response.usage.prompt_tokens, output_tokens=0)
            else:
                logger.warning(f"No usage info in response: {response}")

            fetched_embeddings = {
                text: item.embedding for text, item in zip(missing_texts, model_embeddings, strict=True)
            }
            if self._cache:
                self._cache.set_many(fetched_embeddings)
            for text, embedding in fetched_embeddings.items():
                for index in text_positions[text]:
                    results[index] = embedding

        # 任一位置缺失都直接失败，避免静默返回错位或长度不一致的结果。
        missing_indexes = [index for index, embedding in enumerate(results) if embedding is None]
        if missing_indexes:
            raise RuntimeError(
                f"Missing embeddings for positions {missing_indexes}; expected {len(texts)} vectors, got partial results"
            )

        completed_results = [embedding for embedding in results if embedding is not None]
        if missing_texts:
            cleaned_entries = self._cache.cleanup()
            if cleaned_entries > 0:
                logger.debug(f"Embedding cache cleanup: deleted_entries={cleaned_entries}")
        return completed_results

    def _generate(self, texts: list[str]) -> CreateEmbeddingResponse:
        last_error: Exception | None = None
        for i in range(self.retries):
            try:
                response = self._client.embeddings.create(
                    model=self.name,
                    input=texts,
                    dimensions=self.vector_size,
                    extra_body={
                        "consume_type": "api",
                    },
                )
                embeddings = response.data
                if len(embeddings) != len(texts):
                    raise ValueError(f"{self.name} generate error: invalid number of embeddings {len(embeddings)}")
                for embedding in embeddings:
                    if len(embedding.embedding) != self.vector_size:
                        raise ValueError(f"{self.name} generate error: invalid vector size {len(embedding.embedding)}")
                return response
            except Exception as e:
                last_error = e
                logger.warning(f"[retry:{i+1}/{self.retries}] {self.name} generate error: {e}")
        if last_error is None:
            raise RuntimeError(f"{self.name} generate failed after {self.retries} retries")
        raise RuntimeError(f"{self.name} generate failed after {self.retries} retries") from last_error
