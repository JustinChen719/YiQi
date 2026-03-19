import json
import urllib.error
import urllib.request

from core.schemas.interface.control import ControlResponse


class ControlClient:
    def __init__(
        self,
        host: str,
        port: int,
        path: str = "/control/command",
        timeout_seconds: float = 3.0,
    ):
        self._host = host
        self._port = port
        self._path = path
        self._timeout_seconds = timeout_seconds

    def send(self, command_text: str) -> ControlResponse:
        url = f"http://{self._host}:{self._port}{self._path}"
        payload = json.dumps({"command": command_text}, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url=url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout_seconds) as response:
                data = response.read()
        except urllib.error.HTTPError as e:
            return ControlResponse(ok=False, message=f"control http error: {e.code}")
        except Exception as e:
            return ControlResponse(ok=False, message=f"control server unavailable: {e}")

        try:
            payload = json.loads(data.decode("utf-8"))
            return ControlResponse(
                ok=bool(payload.get("ok", False)),
                message=str(payload.get("message", "")),
            )
        except Exception as e:
            return ControlResponse(ok=False, message=f"invalid control response: {e}")
