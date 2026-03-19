from core.interface.commands.base import BaseCommand, CommandRuntime


class PingCommand(BaseCommand):
    name = "ping"
    intro = "连通性检查"

    def execute(self, args: list[str], runtime: CommandRuntime) -> str:
        lines: list[str] = [
            "Ping",
            "- status: ok",
            "- reply: Pong!",
        ]
        return "\n".join(lines)
