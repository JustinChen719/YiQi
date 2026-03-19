from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class TimeUtil:
    def __init__(self, timezone: str = "Asia/Shanghai"):
        self._timezone = self._build_timezone(timezone)

    @staticmethod
    def _build_timezone(timezone: str) -> ZoneInfo:
        try:
            return ZoneInfo(timezone)
        except ZoneInfoNotFoundError as e:
            raise ValueError(f"Invalid timezone: {timezone}") from e

    def set_timezone(self, timezone: str) -> None:
        self._timezone = self._build_timezone(timezone)

    def now(self, timezone: str | None = None) -> int:
        """
        获取当前时间戳（毫秒）

        Args:
            timezone (str | None, optional): 时区名称，如 "Asia/Shanghai"。如果为 None，则使用实例默认时区。默认为 None。

        Returns:
            int: 当前时间的毫秒级时间戳
        """
        tz = self._build_timezone(timezone) if timezone else self._timezone
        return int(datetime.now(tz).timestamp() * 1000)

    def to_str(self, timestamp: int, timezone: str | None = None) -> str:
        """
        将时间戳转换为 YYYY-MM-DD HH:MM:SS 格式字符串

        Args:
            timestamp (int): 毫秒级时间戳
            timezone (str | None, optional): 时区名称，如 "Asia/Shanghai"。如果为 None，则使用实例默认时区。默认为 None。

        Returns:
            str: 格式化后的时间字符串 (YYYY-MM-DD HH:MM:SS)
        """
        tz = self._build_timezone(timezone) if timezone else self._timezone
        return datetime.fromtimestamp(timestamp / 1000, tz).strftime("%Y-%m-%d %H:%M:%S")

    def now_str(self, timezone: str | None = None) -> str:
        """
        获取当前时间的 YYYY-MM-DD HH:MM:SS 格式字符串

        Args:
            timezone (str | None, optional): 时区名称，如 "Asia/Shanghai"。如果为 None，则使用实例默认时区。默认为 None。

        Returns:
            str: 当前时间的 YYYY-MM-DD HH:MM:SS 格式字符串
        """
        tz = self._build_timezone(timezone) if timezone else self._timezone
        return datetime.now(tz).strftime("%Y-%m-%d %H:%M:%S")

    def to_duration_str(self, seconds: float) -> str:
        """
        将秒数转换为可读时长字符串

        规则:
            - 小于 1 分钟: Xs
            - 小于 1 小时: Xm Ys
            - 小于 1 天: Xh Ym Zs
            - 1 天及以上: Xd Xh Xm Xs
        """
        total_seconds: int = max(0, int(seconds))
        minute: int = 60
        hour: int = 3600
        day: int = 86400

        if total_seconds < minute:
            return f"{total_seconds}s"
        if total_seconds < hour:
            minutes, remain_seconds = divmod(total_seconds, minute)
            return f"{minutes}m {remain_seconds}s"
        if total_seconds < day:
            hours, remainder = divmod(total_seconds, hour)
            minutes, remain_seconds = divmod(remainder, minute)
            return f"{hours}h {minutes}m {remain_seconds}s"

        days, remainder = divmod(total_seconds, day)
        hours, remainder = divmod(remainder, hour)
        minutes, remain_seconds = divmod(remainder, minute)
        return f"{days}d {hours}h {minutes}m {remain_seconds}s"


time = TimeUtil()
