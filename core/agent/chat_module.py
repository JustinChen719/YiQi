from openai.types.chat import ChatCompletionMessageParam

from core.utils import logger
from core.model.chat_model import ChatModel
from core.configs.prompts.chat import build_chat_style_user_prompt


class ChatModule:
    def __init__(
        self,
        chat_model: ChatModel,
    ):
        self._chat_model = chat_model
        logger.info("Chat module loaded")

    def chat(self, context: list[ChatCompletionMessageParam]):
        # todo 完善上下文装配机制
        personality = (
            "Calm, observant, and concise. "
            "Usually sounds grounded, practical, and lightly warm rather than overly enthusiastic. "
            "Tends to speak directly, but not harshly."
        )
        catchphrases = """
- 我来整理一下
- 这件事可以这样处理
- 先看关键点
""".strip()
        reference_quotes = """
- 复杂问题先拆开，逐个处理。
- 不急着下结论，先把上下文对齐。
- 能直接落地的方案，通常比抽象讨论更有价值。
- 先别把问题说大，先把真正卡住的地方找出来。
""".strip()

        style_prompt = build_chat_style_user_prompt(
            personality_text=personality,
            catchphrases_text=catchphrases,
            reference_quotes_text=reference_quotes,
        )
        messages = [*context, {"role": "user", "content": style_prompt}]
        response = self._chat_model.generate_stream(messages=messages)

        for chunk in response:
            if chunk.choices and chunk.choices[0].delta.content:
                delta = chunk.choices[0].delta.content
                yield delta
