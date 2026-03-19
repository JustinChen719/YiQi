from openai.types import CreateEmbeddingResponse

from core.utils.logger import logger
from core.schemas.config import ModelItemConfig
from core.model.base import BaseModel

# todo 完善cache机制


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

    @classmethod
    def from_config(cls, config: ModelItemConfig) -> "EmbeddingModel":
        if config.embedding_vector_size is None:
            raise ValueError(f"{config.name} embedding_vector_size is None")
        return EmbeddingModel(
            name=config.name,
            base_url=config.base_url,
            api_key=config.api_key,
            vector_size=config.embedding_vector_size,
        )

    def generate(self, texts: list[str]) -> list[list[float]]:
        """
        生成文本对应的向量表示。

        Args:
            texts (list[str]): 需要生成向量的输入文本列表。

        Returns:
            list[float]: 模型返回的 embedding 向量列表。
        """
        response = self._generate(texts)
        sorted_embeddings = sorted(response.data, key=lambda x: x.index)

        if response.usage:
            self._add_usage(
                input_tokens=response.usage.prompt_tokens,
                output_tokens=0,
            )
        else:
            logger.warning(f"No usage info in response: {response}")

        return [embedding.embedding for embedding in sorted_embeddings]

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
