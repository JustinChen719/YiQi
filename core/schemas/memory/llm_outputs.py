from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from core.schemas.memory.actions import Action
from core.schemas.memory.ontology import EntityType, FactType
from core.schemas.memory.records import Entity, Fact


NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class MemoryCompactionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(..., description="Compacted memory content")


class MemoryExtractionFactPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fact: NonEmptyText = Field(..., description="Natural language fact text")
    fact_type: FactType = Field(..., description="Relationship Type")
    entity_a: NonEmptyText = Field(..., description="Subject entity name")
    entity_a_type: EntityType = Field(..., description="Subject entity type")
    entity_b: NonEmptyText = Field(..., description="Object entity name")
    entity_b_type: EntityType = Field(..., description="Object entity type")

    def to_fact(self) -> Fact:
        return Fact(
            fact=self.fact,
            fact_type=self.fact_type,
            entity_a=Entity(id=None, name=self.entity_a, type=self.entity_a_type),
            entity_b=Entity(id=None, name=self.entity_b, type=self.entity_b_type),
        )


class MemoryExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    facts: list[MemoryExtractionFactPayload] = Field(default_factory=list)
    entity_keywords: list[NonEmptyText] = Field(default_factory=list, max_length=3)
    fact_keywords: list[NonEmptyText] = Field(default_factory=list, max_length=3)


class MemoryUpdateResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actions: list[Action] = Field(default_factory=list)
