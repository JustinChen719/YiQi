from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator


class RuntimeConfig(BaseModel):
    """运行时配置，承载当前进程启动后会直接使用的本地运行参数。"""

    host: str = Field("127.0.0.1", min_length=1, description="Gateway Host")
    port: int = Field(17170, ge=1, le=65535, description="Gateway Port")
    task_scheduler_max_workers: int = Field(4, ge=1, description="Task Scheduler Max Workers")
    short_term_max_message_size: int = Field(128, ge=2, description="Short-Term Memory Max Message Size")
    short_term_context_rounds: int = Field(8, ge=1, description="Short-Term Memory Context Rounds")
    short_term_compact_rounds: int = Field(12, ge=1, description="Short-Term Memory Compact Rounds")
    memory_curator_reflection_interval_turns: int = Field(
        3, ge=1, description="Memory Curator Reflection Interval Turns (effective=min(3, value))"
    )
    memory_curator_pending_flush_threshold: int = Field(24, ge=1, description="Memory Curator Pending Flush Threshold")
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
        max_rounds = self.short_term_max_message_size // 2
        if self.short_term_context_rounds > max_rounds:
            raise ValueError("short_term_context_rounds must be less than or equal to short_term_max_message_size // 2")
        if self.short_term_compact_rounds > max_rounds:
            raise ValueError("short_term_compact_rounds must be less than or equal to short_term_max_message_size // 2")
        if self.short_term_compact_rounds < self.short_term_context_rounds:
            raise ValueError("short_term_compact_rounds must be greater than or equal to short_term_context_rounds")
        self.memory_curator_reflection_interval_turns = min(3, self.memory_curator_reflection_interval_turns)
        return self
