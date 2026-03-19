from pydantic import BaseModel


class ControlCommandPayload(BaseModel):
    command: str


class ControlResponse(BaseModel):
    ok: bool
    message: str
