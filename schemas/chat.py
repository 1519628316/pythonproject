from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

NonEmptyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
AnswerType = Literal["answer", "clarification", "not_found", "no_context"]


class ChatRequest(BaseModel):
    session_id: NonEmptyText
    query: NonEmptyText


class ConfirmRequest(BaseModel):
    session_id: NonEmptyText
    thread_id: NonEmptyText
    selections: NonEmptyText | dict[NonEmptyText, NonEmptyText]
    stream: bool = False


class Reference(BaseModel):
    id: int
    source: str | None = None
    title: str | None = None
    file_title: str | None = None
    item_name: str | None = None
    chunk_id: int | str | None = None
    url: str | None = None


class ChatResponse(BaseModel):
    status: Literal["completed", "waiting_confirmation"]
    session_id: str
    thread_id: str
    message_id: str | None = None
    assistant_message_id: str | None = None
    answer_type: AnswerType
    answer: str
    item_names: list[str] = Field(default_factory=list)
    candidate_items: list[str] = Field(default_factory=list)
    candidate_groups: dict[str, list[str]] = Field(default_factory=dict)
    selected_items: dict[str, str] = Field(default_factory=dict)
    unmatched_items: list[str] = Field(default_factory=list)
    references: list[Reference] = Field(default_factory=list)


class HistoryMessage(BaseModel):
    message_id: str = Field(validation_alias="_id")
    thread_id: str | None = None
    role: Literal["user", "assistant"]
    text: str
    ts: float
    rewritten_query: str | None = None
    answer_type: AnswerType | None = None
    item_names: list[str] | None = None
    image_urls: list[str] | None = None
    candidate_items: list[str] | None = None
    candidate_groups: dict[str, list[str]] | None = None
    selected_items: dict[str, str] | None = None
    unmatched_items: list[str] | None = None
    references: list[Reference] | None = None


class HistoryResponse(BaseModel):
    session_id: str
    messages: list[HistoryMessage]
    limit: int
    offset: int
    has_more: bool
