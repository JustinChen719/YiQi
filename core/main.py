import os
import argparse
import sys
import subprocess
import time as pytime
import threading

os.environ.setdefault("no_proxy", "localhost,127.0.0.1")

from core.utils import logger


def run_daemon(workspace_path: str) -> int:
    workspace_path = os.path.abspath(os.path.expanduser(workspace_path))
    cmd = [sys.executable, "-m", "core.main", "--workspace", workspace_path]
    process = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
        close_fds=True,
    )

    deadline = pytime.time() + 2.0
    started = True
    while pytime.time() < deadline:
        if process.poll() is not None:
            started = False
            break
        pytime.sleep(0.1)

    if started:
        print(f"YiQi daemon started (pid={process.pid})")
        return 0

    print("YiQi daemon failed to start")
    return 1


def run_serve(workspace_path: str) -> int:
    from core.configs import config
    from core.agent.yiqi import YiQi
    from core.interface.gateway import Gateway

    config.load(workspace_path=workspace_path)
    runtime_config = config.get_snapshot().runtime
    assistant = YiQi(config.get_snapshot())
    stop_event = threading.Event()
    gateway: Gateway = Gateway(
        host=runtime_config.host,
        port=runtime_config.port,
        agent=assistant,
        stop_event=stop_event,
    )
    try:
        gateway.start()
        while not stop_event.wait(1):
            pass
        return 0
    except KeyboardInterrupt:
        logger.info("Gateway stopped by keyboard interrupt")
        return 0
    finally:
        gateway.stop()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="yiqi")
    parser.add_argument("--workspace", default="./workspace")
    args, commands = parser.parse_known_args(argv)

    try:
        if commands and commands[0] != "start":
            # 执行指令
            from core.configs import config
            from core.interface.control.client import ControlClient

            config.load(workspace_path=args.workspace)
            runtime_config = config.get_snapshot().runtime
            client = ControlClient(host=runtime_config.host, port=runtime_config.port)
            command_text = " ".join(commands).strip()
            response = client.send(command_text)
            print(response.message)
            return 0 if response.ok else 1
        else:
            # 启动任务
            from core.configs import config, WorkspaceWizard

            wizard = WorkspaceWizard()
            valid = config.validate(args.workspace)
            if not valid:
                if not wizard.run(args.workspace):
                    return 1

            if commands and commands[0] == "start":
                return run_daemon(args.workspace)
            else:
                return run_serve(args.workspace)

    except (RuntimeError, ConnectionError) as e:
        logger.critical(f"Startup failed: {e}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
