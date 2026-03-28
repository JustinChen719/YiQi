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
    ):
        super().__init__(name, base_url, api_key, timeout, retries)

        self.vector_size = vector_size
        self._cache = EmbeddingCache(
            model_name=name,
            vector_size=vector_size,
        )

    @classmethod
    def from_config(cls, model_config: ModelItemConfig) -> "EmbeddingModel":
        if model_config.embedding_vector_size is None:
            raise ValueError(f"{model_config.name} embedding_vector_size is None")
        return EmbeddingModel(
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

        results: list[list[float] | None] = [None] * len(texts)
        missing_texts: list[str] = []
        missing_positions: dict[str, list[int]] = {}
        cached_embeddings = self._cache.get_many(texts) if self._cache else {}

        # 统计未命中缓存的文本
        for index, text in enumerate(texts):
            cached_embedding = cached_embeddings.get(text)
            if cached_embedding is not None:
                results[index] = cached_embedding
                logger.debug(f"Hit cache for '{text}'")
                continue
            if text not in missing_positions:
                missing_texts.append(text)
                missing_positions[text] = []
            missing_positions[text].append(index)

        # 生成未命中缓存的文本的向量
        if missing_texts:
            response = self._generate(missing_texts)
            sorted_embeddings = sorted(response.data, key=lambda x: x.index)

            if response.usage:
                self._add_usage(
                    input_tokens=response.usage.prompt_tokens,
                    output_tokens=0,
                )
            else:
                logger.warning(f"No usage info in response: {response}")

            new_embeddings = {
                text: embedding.embedding for text, embedding in zip(missing_texts, sorted_embeddings, strict=True)
            }
            if self._cache:
                self._cache.set_many(new_embeddings)
            for text, embedding in new_embeddings.items():
                for index in missing_positions[text]:
                    results[index] = embedding

        return [embedding for embedding in results if embedding is not None]

    def _generate(self, texts: list[str]) -> CreateEmbeddingResponse:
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
                logger.warning(f"[retry:{i+1}/{self.retries}] {self.name} generate error: {e}")
        raise Exception(f"{self.name} generate failed after {self.retries} retries")
