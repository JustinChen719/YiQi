CONTEXT_TEXT_TEMPLATE = """
[Context Package]

[Participants]
- assistant_name: {agent_name}
- user_name: {user_name}

[Current User Input]
{current_user_input_text}

[Recent Conversation Text]
{recent_conversation_text}

[Last Compacted Short-Term Memory Text]
{last_compacted_context_text}

[Recalled Long-Term Memory Text]
{recalled_memory_text}
"""


def build_context_text(
    *,
    agent_name: str,
    user_name: str,
    current_user_input_text: str,
    recent_conversation_text: str,
    last_compacted_context_text: str | None = None,
    recalled_memory_text: str | None = None,
) -> str:
    normalized_current_user_input_text = current_user_input_text.strip() or "No current user input."
    normalized_recent_conversation_text = recent_conversation_text.strip() or "No recent conversation text."
    normalized_last_compacted_context_text = (
        last_compacted_context_text or ""
    ).strip() or "No compacted short-term memory text."
    normalized_recalled_memory_text = (recalled_memory_text or "").strip() or "No recalled long-term memory text."

    return CONTEXT_TEXT_TEMPLATE.format(
        agent_name=agent_name,
        user_name=user_name,
        current_user_input_text=normalized_current_user_input_text,
        recent_conversation_text=normalized_recent_conversation_text,
        last_compacted_context_text=normalized_last_compacted_context_text,
        recalled_memory_text=normalized_recalled_memory_text,
    )
