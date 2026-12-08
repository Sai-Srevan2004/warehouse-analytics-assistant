from langchain_core.messages import AIMessage, HumanMessage

MAX_HISTORY_MESSAGES = 12


def update_conversation_history(
    messages: list,
    user_question: str,
    final_answer: str,
) -> list:
    history = [
        *messages,
        HumanMessage(content=user_question),
        AIMessage(content=final_answer),
    ]
    return history[-MAX_HISTORY_MESSAGES:]
