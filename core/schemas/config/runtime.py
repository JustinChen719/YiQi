from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator


class RuntimeConfig(BaseModel):
    """运行时配置，承载当前进程启动后会直接使用的本地运行参数。"""

    host: str = Field("127.0.0.1", min_length=1, description="Gateway Host")
    port: int = Field(17170, ge=1, le=65535, description="Gateway Port")
    task_scheduler_max_workers: int = Field(4, ge=1, description="Task Scheduler Max Workers")
    embedding_cache_max_entries: int = Field(2000, ge=1, description="Embedding Cache Max Entries")
    embedding_cache_cleanup_threshold: int = Field(3000, ge=1, description="Embedding Cache Cleanup Threshold")
    timezone: str = Field("Asia/Shanghai", min_length=1, description="Timezone, e.g. Asia/Shanghai")

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as e:
            raise ValueError(f"Invalid timezone: {value}") from e
        return value

    @model_validator(mode="after")
    def validate_embedding_cache_thresholds(self) -> "RuntimeConfig":
        if self.embedding_cache_cleanup_threshold < self.embedding_cache_max_entries:
            raise ValueError(
                "embedding_cache_cleanup_threshold must be greater than or equal to embedding_cache_max_entries"
            )
        return self
