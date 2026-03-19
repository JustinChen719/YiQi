__all__ = ["YiQi"]


def __getattr__(name):
    if name == "YiQi":
        from core.agent.yiqi import YiQi

        return YiQi
    raise AttributeError(f"module {__name__} has no attribute {name}")
