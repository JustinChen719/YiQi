import os
import subprocess
import sys
from pathlib import Path

from core.configs import WorkspaceWizard


def _run(command: list[str]) -> int:
    return subprocess.call(command)


def _main_command(workspace_dir: Path) -> list[str]:
    return [sys.executable, "-m", "core.main", "--workspace", str(workspace_dir)]


def main() -> int:
    workspace_dir = Path(os.getenv("YIQI_WORKSPACE_DIR", "/app/workspace")).expanduser()
    workspace_dir.mkdir(parents=True, exist_ok=True)
    config_path = workspace_dir / "yiqi.json"

    if not config_path.exists():
        if not sys.stdin.isatty():
            print(
                "Missing workspace config: /app/workspace/yiqi.json\n"
                "Run interactive init first: docker compose run --rm yiqi",
                file=sys.stderr,
            )
            return 1
        wizard = WorkspaceWizard()
        return 0 if wizard.run(str(workspace_dir)) else 1

    return _run(_main_command(workspace_dir))


if __name__ == "__main__":
    raise SystemExit(main())
