from core.interface.commands.base import BaseCommand, CommandRuntime


class StopCommand(BaseCommand):
    name = "stop"
    intro = "停止当前服务"

    def execute(self, args: list[str], runtime: CommandRuntime) -> str:
        runtime.stop_event.set()
        lines: list[str] = [
            "Stop",
            "- status: accepted",
            "- message: Stopping YiQi service.",
        ]
        return "\n".join(lines)
