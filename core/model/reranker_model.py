from typing import Any

from core.utils.logger import logger
from core.schemas.config import ModelItemConfig
from core.model.base import BaseModel


class RerankerModel(BaseModel):
    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str,
        top_n: int,
        timeout: int = 60,
        retries: int = 3,
    ):
        super().__init__(name, base_url, api_key, timeout, retries)

        self.top_n = top_n

    @classmethod
    def from_config(cls, config: ModelItemConfig) -> "RerankerModel":
        return RerankerModel(
            name=config.name,
            base_url=config.base_url,
            api_key=config.api_key,
            top_n=config.reranker_top_n or 5,
        )

    def rerank(
        self,
        query: str,
        documents: list[str],
        top_n: int | None = None,
    ) -> list[dict[str, Any]]:
        """
        对文档列表进行重排序。

        Args:
            query (str): 用于重排序的查询文本。
            documents (list[str]): 待重排序的文档列表。
            top_n (int | None): 返回结果数量，默认值为None。

        Returns:
            list[dict[str, Any]]: 重排序后的结果列表。
        """
        if top_n is None:
            top_n = self.top_n
        response = self._generate(query, documents, top_n)

        if "usage" in response:
            usage = response["usage"]
            self._add_usage(
                input_tokens=usage.get("prompt_tokens", 0),
                output_tokens=usage.get("completion_tokens", 0),
            )
        else:
            logger.warning(f"No usage info in response: {response}")

        return response.get("results", [])

    def _generate(
        self,
        query: str,
        documents: list[str],
        top_n: int,
    ) -> dict[str, Any]:
        for i in range(self.retries):
            try:
                response = self._client.post(
                    path="rerank",
                    body={
                        "model": self.name,
                        "query": query,
                        "documents": documents,
                        "top_n": top_n,
                    },
                    cast_to=dict,
                )
                return response
            except Exception as e:
                logger.warning(f"[retry:{i+1}/{self.retries}] {self.name} rerank error: {e}")
        raise Exception(f"{self.name} rerank failed after {self.retries} retries")
