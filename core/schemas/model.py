from pydantic import BaseModel


class ModelUsage(BaseModel):
    input_tokens: int
    output_tokens: int
    total_tokens: int

