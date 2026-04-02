from __future__ import annotations

from typing import Annotated, Any, Literal, TypeAlias

from pydantic import BaseModel, Field, StringConstraints


NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class WsUserMessage(BaseModel):
    type: Literal["user_message"] = "user_message"
    request_id: NonEmptyText
    text: NonEmptyText


class WsAckMessage(BaseModel):
    type: Literal["ack"] = "ack"
    request_id: NonEmptyText


class WsDeltaMessage(BaseModel):
    type: Literal["delta"] = "delta"
    request_id: NonEmptyText
    content: str


class WsDoneMessage(BaseModel):
    type: Literal["done"] = "done"
    request_id: NonEmptyText


class WsErrorMessage(BaseModel):
    type: Literal["error"] = "error"
    code: NonEmptyText
    message: NonEmptyText
    request_id: NonEmptyText | None = None


class WsSystemMessage(BaseModel):
    type: Literal["system"] = "system"
    event: NonEmptyText
    detail: dict[str, Any] = Field(default_factory=dict)


WsOutboundMessage: TypeAlias = WsAckMessage | WsDeltaMessage | WsDoneMessage | WsErrorMessage | WsSystemMessage
