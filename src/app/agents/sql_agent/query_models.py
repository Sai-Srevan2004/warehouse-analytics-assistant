from pydantic import BaseModel, Field


class QueryCurationResult(BaseModel):
    curated_ques: str = Field(
        description="The complete, clear user question after resolving follow-ups."
    )

    prompt_query_context: str = Field(
        description="Relevant intent, filters, entities, and requirements "
        "to guide SQL generation."
    )

    comments: str = Field(
        description="READY if the question is clear, or CLARIFICATION_REQUIRED "
        "followed by the missing information."
    )
