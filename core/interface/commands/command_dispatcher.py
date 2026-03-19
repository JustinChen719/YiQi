from dataclasses import dataclass
from threading import Event
from typing import TYPE_CHECKING

from core.utils import logger
from core.interface.commands.base import BaseCommand, CommandRuntime
from core.interface.commands.ping_command import PingCommand
from core.interface.commands.reload_command import ReloadCommand
from core.interface.commands.status_command import StatusCommand
from core.interface.commands.stop_command import StopCommand
from core.interface.commands.usage_command import UsageCommand

if TYPE_CHECKING:
    from core.agent.yiqi import YiQi
    from core.interface.gateway import Gateway


BUILTIN_COMMANDS: tuple[type[BaseCommand], ...] = (
    PingCommand,
    StatusCommand,
    StopCommand,
    UsageCommand,
    ReloadCommand,
)


@dataclass(frozen=True)
class CommandResult:
    ok: bool
    message: str


class CommandDispatcher:
    HELP_COMMAND = "help"
    HELP_INTRO = "显示所有可用命令与简介"

    def __init__(
        self,
        agent: "YiQi",
        gateway: "Gateway",
        stop_event: Event,
    ):
        self._agent = agent
        self._gateway = gateway
        self._stop_event = stop_event
        self._commands: dict[str, BaseCommand] = {}
        for command_type in BUILTIN_COMMANDS:
            self._commands[command_type.name] = command_type()
        logger.info("Command dispatcher loaded")

    def execute(self, command_line: str) -> CommandResult:
        parts: list[str] = self._parse_command_line(command_line)
        if not parts:
            return CommandResult(ok=False, message="Empty command")

        main_command: str = parts[0]
        sub_commands: list[str] = parts[1:]
        if main_command == self.HELP_COMMAND:
            return CommandResult(ok=True, message=self._render_help())

        command: BaseCommand | None = self._commands.get(main_command)
        if command is None:
            return CommandResult(ok=False, message=f"Unknown command: {main_command}")

        try:
            runtime: CommandRuntime = CommandRuntime(
                agent=self._agent,
                gateway=self._gateway,
                dispatcher=self,
                stop_event=self._stop_event,
            )
            result: str | None = command.execute(sub_commands, runtime)
            return CommandResult(ok=True, message=str(result) if result is not None else "")
        except Exception as e:
            logger.error(f"Error executing command {command.name}: {e}")
            return CommandResult(ok=False, message=f"Error executing command: {e}")

    def _parse_command_line(self, command_line: str) -> list[str]:
        raw_parts: list[str] = command_line.strip().split()
        if not raw_parts:
            return []

        parts: list[str] = raw_parts[:]
        return parts

    def _render_help(self) -> str:
        lines: list[str] = [
            "Help",
            "- commands:",
        ]
        for command in self._commands.values():
            lines.append(f"  - {command.name}: {command.intro}")
        lines.append(f"  - {self.HELP_COMMAND}: {self.HELP_INTRO}")
        return "\n".join(lines)
