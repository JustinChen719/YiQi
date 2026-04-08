from enum import Enum

from pydantic import BaseModel, Field

from core.schemas.memory.ontology import EntityType, FactType


class ActionType(str, Enum):
    ADD = "ADD"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    IGNORE = "IGNORE"


class Action(BaseModel):
    type: ActionType = Field(..., description="Action Type")
    fact_id: str | None = Field(None, description="ID token of the fact. Null for ADD.")
    fact_type: FactType = Field(..., description="Relationship Type (Edge Label)")
    entity_a: str = Field(..., description="Subject Entity Name")
    entity_a_type: EntityType = Field(..., description="Subject Entity Type")
    entity_b: str = Field(..., description="Object Entity Name")
    entity_b_type: EntityType = Field(..., description="Object Entity Type")

    fact: str = Field(..., description="The merged or new fact text content")
    old_fact: str | None = Field(None, description="Previous content for logging")
