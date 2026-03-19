from core.interface.commands.base import BaseCommand, CommandRuntime


class UsageCommand(BaseCommand):
    name = "usage"
    intro = "打印模型使用统计"

    def execute(self, args: list[str], runtime: CommandRuntime) -> str:
        runtime.agent.print_usage()
        lines: list[str] = [
            "Usage",
            "- status: ok",
            "- message: Usage statistics printed to console.",
        ]
        return "\n".join(lines)
