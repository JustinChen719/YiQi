from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from threading import Event
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.agent.yiqi import YiQi
    from core.interface.commands.command_dispatcher import CommandDispatcher
    from core.interface.gateway import Gateway


@dataclass(frozen=True)
class CommandRuntime:
    agent: "YiQi"
    gateway: "Gateway"
    dispatcher: "CommandDispatcher"
    stop_event: Event


class BaseCommand(ABC):
    name: str
    intro: str

    @abstractmethod
    def execute(self, args: list[str], runtime: CommandRuntime) -> str | None:
        raise NotImplementedError
