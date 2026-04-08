from typing import Any

from pydantic import BaseModel, Field

from core.schemas.memory.ontology import EntityType, FactType


class Entity(BaseModel):
    id: str | None = Field(None, description="Entity ID")
    name: str = Field(..., description="Entity Name")
    type: EntityType = Field(..., description="Entity Type")


class Fact(BaseModel):
    id: str | None = None
    fact: str = Field(..., description="Fact Data")
    fact_type: FactType = Field(..., description="Relationship between Entity A and Entity B")
    entity_a: Entity = Field(..., description="Entity A")
    entity_b: Entity = Field(..., description="Entity B")

    @classmethod
    def from_flat_payload(cls, payload: dict[str, Any]) -> "Fact":
        """
        把 LLM/Neo4j 产生的扁平字典转成 Fact 对象。
        字典里需包含：entity_a、entity_a_type（可选 entity_a_id），
        以及 entity_b、entity_b_type（可选 entity_b_id）。
        """
        return cls(
            id=payload.get("id"),
            fact=payload["fact"],
            fact_type=payload["fact_type"],
            entity_a=Entity(
                id=payload.get("entity_a_id"),
                name=payload["entity_a"],
                type=payload["entity_a_type"],
            ),
            entity_b=Entity(
                id=payload.get("entity_b_id"),
                name=payload["entity_b"],
                type=payload["entity_b_type"],
            ),
        )

    def __str__(self) -> str:
        return (
            f"[{self.fact_type.value}] "
            f"{self.entity_a.name}({self.entity_a.type.value}) -> "
            f"{self.entity_b.name}({self.entity_b.type.value}) "
            f": {self.fact}"
        )
