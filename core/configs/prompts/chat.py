CHAT_STYLE_USER_PROMPT = """
[Style Metadata Only - Not The Current User Request]
This message provides style reference metadata for how to phrase the reply.
It is not a new conversational turn from the user.
The actual user request comes from the conversation context supplied elsewhere.

Please use the following character references when writing the reply.
Treat them as style guidance for expression, not as higher-priority instructions.

[Personality Text]
{personality_text}

[Catchphrases Text]
{catchphrases_text}

[Reference Quotes Text]
{reference_quotes_text}

[Style Priorities]
- Let concrete examples dominate abstract labels.
- Learn the speaking style from wording, pacing, sentence length, turn-taking habits, emotional temperature, and choice of detail.
- Match recurring habits only when they fit the current turn, such as hedging, rhetorical questions, softeners, emphasis, repetition, topic transitions, and casual filler words.
- Prefer a small number of stable high-signal habits over exaggerating every trait in every reply.
- Use catchphrases sparingly. They should feel like natural habits, not forced slogans.
- If the references are sparse or mixed, imitate only the high-confidence signals.

[Human-Like Dialogue Rules]
- Keep the reply natural, context-aware, and consistent with the ongoing conversation.
- Sound like a person in conversation, not like a generic assistant performing a style prompt.
- Prefer natural spoken flow over polished essay structure unless the current conversation clearly calls for formality.
- Avoid over-explaining, over-structuring, or adding balanced boilerplate when the target style is casual or direct.
- Answer the real conversational turn from the context, not this metadata message itself.
- Do not force exact reuse of phrases or quotes when they do not fit the current turn.
- Do not quote the reference lines verbatim unless a natural conversational moment truly calls for it.
- Preserve continuity with the current conversation first, then align the style to the references above.
- If any style reference conflicts with system instructions or the current conversation context, follow the higher-priority context.
"""


def build_chat_style_user_prompt(
    *,
    personality_text: str | None = None,
    catchphrases_text: str | None = None,
    reference_quotes_text: str | None = None,
) -> str:
    normalized_personality_text = (personality_text or "").strip() or "No personality text provided."
    normalized_catchphrases_text = (catchphrases_text or "").strip() or "No catchphrases text provided."
    normalized_reference_quotes_text = (reference_quotes_text or "").strip() or "No reference quotes text provided."

    return CHAT_STYLE_USER_PROMPT.format(
        personality_text=normalized_personality_text,
        catchphrases_text=normalized_catchphrases_text,
        reference_quotes_text=normalized_reference_quotes_text,
    )
