from core.interface.commands.base import BaseCommand, CommandRuntime


class ReloadCommand(BaseCommand):
    name = "reload"
    intro = "重载 Agent 配置"

    def execute(self, args: list[str], runtime: CommandRuntime) -> str:
        runtime.agent.reload()
        lines: list[str] = [
            "Reload",
            "- status: ok",
            "- message: Agent configuration reloaded.",
        ]
        return "\n".join(lines)
