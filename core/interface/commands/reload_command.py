from core.configs import config
from core.interface.commands.base import BaseCommand, CommandRuntime


class ReloadCommand(BaseCommand):
    name = "reload"
    intro = "重载 Agent 配置"

    def execute(self, args: list[str], runtime: CommandRuntime) -> str:
        config.reload()
        runtime.agent.reload(config.get_snapshot())
        lines: list[str] = [
            "Reload",
            "- status: ok",
            "- message: Agent configuration reloaded.",
        ]
        return "\n".join(lines)
