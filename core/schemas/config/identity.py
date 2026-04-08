from pydantic import BaseModel, Field


class YiQiConfig(BaseModel):
    """YiQi 自身身份配置，描述 agent 的名字、稳定 ID 与创建时间。"""

    agent_name: str = Field(..., min_length=1, description="Agent Name")
    agent_id: str = Field(..., min_length=1, description="Agent ID")
    create_time: int = Field(..., ge=0, description="Create Time")


class UserConfig(BaseModel):
    """用户身份配置，描述当前服务默认面向的用户是谁。"""

    user_name: str = Field(..., min_length=1, description="User Name")
    user_id: str = Field(..., min_length=1, description="User ID")
