from typing import TYPE_CHECKING

from fastapi import APIRouter

from core.schemas.interface.control import ControlCommandPayload, ControlResponse
from core.schemas.interface.gateway import GatewayControlResponse, GatewayRequest, SourceType

if TYPE_CHECKING:
    from core.interface.gateway import Gateway


class ControlRouter:
    base_url = "/control"

    @classmethod
    def create(cls, gateway: "Gateway") -> APIRouter:
        router: APIRouter = APIRouter(prefix=cls.base_url)

        @router.post(path=f"/command")
        async def control_command(payload: ControlCommandPayload) -> ControlResponse:
            request = GatewayRequest(input_text=payload.command, source=SourceType.CONTROL)
            response: GatewayControlResponse = gateway.handle_control_request(request)
            return ControlResponse(ok=response.ok, message=response.content)

        return router
