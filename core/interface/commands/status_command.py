from core.interface.commands.base import BaseCommand, CommandRuntime
from core.utils import clock


class StatusCommand(BaseCommand):
    name = "status"
    intro = "显示当前服务状态"

    def execute(self, args: list[str], runtime: CommandRuntime) -> str:
        status = runtime.gateway.status()
        uptime_text: str = clock.to_duration_str(status.uptime_seconds)
        lines: list[str] = [
            "Status",
            f"- process_running: {status.process_running}",
            f"- pid: {status.pid}",
            f"- host: {status.host}",
            f"- port: {status.port}",
            f"- http_url: {status.http_url}",
            f"- ws_url: {status.ws_url}",
            f"- thread_alive: {status.thread_alive}",
            f"- thread_name: {status.thread_name or '-'}",
            f"- thread_ident: {status.thread_ident if status.thread_ident is not None else '-'}",
            f"- thread_daemon: {status.thread_daemon if status.thread_daemon is not None else '-'}",
            f"- command_count: {status.command_count if status.command_count is not None else '-'}",
            f"- server_should_exit: {status.server_should_exit}",
            f"- stop_event_set: {status.stop_event_set}",
            f"- created_at_epoch: {int(status.created_at_epoch)}",
            f"- started_at_epoch: {int(status.started_at_epoch)}" if status.started_at_epoch is not None else "- started_at_epoch: -",
            f"- uptime: {uptime_text}",
        ]
        return "\n".join(lines)
