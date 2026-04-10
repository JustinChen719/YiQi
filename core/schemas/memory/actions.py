from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.schemas.common import NonEmptyText
from core.schemas.memory.ontology import EntityType, FactType


class ActionType(str, Enum):
    ADD = "ADD"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    IGNORE = "IGNORE"


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: ActionType = Field(..., description="Action Type")
    fact_id: str | None = Field(None, description="ID token of the fact. Null for ADD.")
    fact_type: FactType = Field(..., description="Relationship Type (Edge Label)")
    entity_a: NonEmptyText = Field(..., description="Subject Entity Name")
    entity_a_type: EntityType = Field(..., description="Subject Entity Type")
    entity_b: NonEmptyText = Field(..., description="Object Entity Name")
    entity_b_type: EntityType = Field(..., description="Object Entity Type")

    fact: NonEmptyText = Field(..., description="The merged or new fact text content")
    old_fact: str | None = Field(None, description="Previous content for logging")

    @field_validator("fact_id")
    @classmethod
    def normalize_fact_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None

    @model_validator(mode="after")
    def validate_required_fact_id(self) -> "Action":
        if self.type in {ActionType.UPDATE, ActionType.DELETE} and not self.fact_id:
            raise ValueError("fact_id is required for UPDATE and DELETE actions")
        return self
