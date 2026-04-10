from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from core.schemas.common import NonEmptyText


class WsUserMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["user_message"] = "user_message"
    request_id: NonEmptyText
    text: NonEmptyText
