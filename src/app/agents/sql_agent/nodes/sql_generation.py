from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.agents.sql_agent.state import SQLAgentState
from app.database.schema_inspector import get_schema_context
from app.prompts.sql_generation import SQL_GENERATION_PROMPT
from app.utils.llm import get_llm
from app.utils.sql_validator import clean_sql


def sql_generation_node(state: SQLAgentState) -> dict:
    if not state["curated_ques"].strip():
        return {
            "generated_sql_query": "",
            "comments": "SQL generation skipped: curated question is empty.",
        }

    chain = (
        ChatPromptTemplate.from_template(SQL_GENERATION_PROMPT)
        | get_llm()
        | StrOutputParser()
    )

    generated_sql = chain.invoke(
        {
            "schema": get_schema_context(),
            "question": state["curated_ques"],
            "context": state["prompt_query_context"],
        }
    )

    return {
        "generated_sql_query": clean_sql(generated_sql),
        "comments": "SQL generated successfully.",
    }
