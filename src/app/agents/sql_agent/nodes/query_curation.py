from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from app.agents.sql_agent.query_models import QueryCurationResult
from app.agents.sql_agent.state import SQLAgentState
from app.prompts.query_curation import QUERY_CURATION_PROMPT
from app.utils.llm import get_llm


def query_curation_node(state: SQLAgentState) -> dict:
    if not state["user_question"].strip():
        return {
            "curated_ques": "",
            "prompt_query_context": "",
            "comments": "CLARIFICATION_REQUIRED: User question is empty.",
        }

    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", QUERY_CURATION_PROMPT),
            MessagesPlaceholder(variable_name="chat_history", optional=True),
            ("human", "LATEST USER QUESTION:\n{user_question}"),
        ]
    )

    chain = prompt | get_llm().with_structured_output(QueryCurationResult)

    try:
        result = chain.invoke(
            {
                "chat_history": state["messages"],
                "user_question": state["user_question"],
            }
        )
    except Exception as error:
        if "tool_use_failed" not in str(error):
            raise
        return {
            "curated_ques": "",
            "prompt_query_context": "",
            "comments": (
                "CLARIFICATION_REQUIRED: Please ask a question about the warehouse "
                "data, for example 'What were the top 5 stores by net sales?'"
            ),
        }

    return {
        "curated_ques": result.curated_ques,
        "prompt_query_context": result.prompt_query_context,
        "comments": result.comments,
    }
