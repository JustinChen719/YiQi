from pydantic import BaseModel, Field


class Neo4jResult(BaseModel):
    fact_id: str = Field(description="The unique identifier of the fact")
    entity_a_id: str = Field(description="The unique identifier of entity A")
    entity_b_id: str = Field(description="The unique identifier of entity B")
