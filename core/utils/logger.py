import logging
import sys

from colorlog import ColoredFormatter


def setup_logger(name="YiQi", level=logging.DEBUG):
    """
    初始化系统或聊天日志记录器

    Args:
        name: 日志记录器名称
        level: 日志级别
        is_chat: 如果为True，则设置为聊天输出（默认无时间戳，无换行）
    """
    logger = logging.getLogger(name)
    logger.propagate = False
    logger.setLevel(level)

    if logger.handlers:
        return logger

    # 系统日志记录器配置
    formatter = ColoredFormatter(
        "%(log_color)s%(asctime)s - %(name)s - [%(filename)s:%(lineno)d] - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        reset=True,
        secondary_log_colors={},
        style="%",
    )

    # 创建控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.terminator = "\n"
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)
    logger.addHandler(console_handler)

    return logger


logger = setup_logger("YiQi")
