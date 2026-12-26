from collections.abc import Iterator
import json
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pymongo.errors import PyMongoError

from processor.query_processor.exceptions import (
    InvalidSelectionError,
    QueryBusyError,
    QueryConflictError,
    QueryNotFoundError,
)
from schemas.chat import ChatRequest, ChatResponse, ConfirmRequest, HistoryResponse
from tool.logger import logger

router = APIRouter(prefix="/api/chat", tags=["知识库问答"])

STATUS_MESSAGES = {
    "node_item_selection": "商品确认完成",
    "node_multi_search": "正在检索知识库和网络资料",
    "node_join": "检索完成，正在融合排序",
    "node_rerank": "精排完成，正在生成答案",
}
SSE_CONTENT = {"text/event-stream": {"schema": {"type": "string"}}}


def _initial_state(payload: ChatRequest) -> dict:
    return {"session_id": payload.session_id, "original_query": payload.query}


def _chat_response(state: dict, interrupted: bool) -> ChatResponse:
    return ChatResponse.model_validate({
        **state,
        "status": "waiting_confirmation" if interrupted else "completed",
    })


def _http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, InvalidSelectionError):
        return HTTPException(status_code=400, detail=str(exc))
    if isinstance(exc, QueryNotFoundError):
        return HTTPException(status_code=404, detail="未找到当前会话的查询任务")
    if isinstance(exc, (QueryBusyError, QueryConflictError)):
        return HTTPException(status_code=409, detail=str(exc))
    logger.exception("问答接口执行失败")
    if isinstance(exc, PyMongoError):
        return HTTPException(status_code=503, detail="会话数据库暂时不可用")
    return HTTPException(status_code=500, detail="查询执行失败，请稍后重试")


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _message_text(content: str | list) -> str:
    if isinstance(content, str):
        return content
    parts = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") in ("text", "output_text"):
            parts.append(block.get("text") or "")
    return "".join(parts)


def _stream_response(workflow, events: Iterator, session_id: str, thread_id: str, initial_status: str):
    def generate():
        try:
            yield _sse("status", {"session_id": session_id, "thread_id": thread_id, "message": initial_status})
            for mode, data in events:
                if mode == "messages":
                    message, metadata = data
                    if metadata.get("langgraph_node") == "node_answer_output":
                        text = _message_text(message.content)
                        if text:
                            yield _sse("delta", {"thread_id": thread_id, "content": text})
                elif mode == "updates":
                    for node in data:
                        if node in STATUS_MESSAGES:
                            yield _sse("status", {"thread_id": thread_id, "message": STATUS_MESSAGES[node]})

            # 等待图完成或暂停并释放执行锁，再向前端发送最终结果。
            snapshot = workflow.compile().get_state({"configurable": {"thread_id": thread_id}})
            result = _chat_response(snapshot.values, bool(snapshot.interrupts))
            data = result.model_dump(mode="json")
            if result.status == "waiting_confirmation":
                yield _sse("clarification", data)
            else:
                if result.references:
                    yield _sse("references", {"thread_id": thread_id, "references": data["references"]})
                yield _sse("done", data)
        except Exception as exc:
            error = _http_error(exc)
            yield _sse("error", {"thread_id": thread_id, "status_code": error.status_code, "detail": error.detail})
        finally:
            events.close()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("", response_model=ChatResponse, summary="知识库问答")
def chat(payload: ChatRequest, request: Request):
    workflow = request.app.state.query_workflow
    try:
        result = workflow.run(_initial_state(payload))
        return _chat_response(result, bool(result.get("__interrupt__")))
    except Exception as exc:
        raise _http_error(exc) from exc


@router.post("/stream", response_class=StreamingResponse, responses={200: {"content": SSE_CONTENT}}, summary="流式知识库问答")
def chat_stream(payload: ChatRequest, request: Request):
    workflow = request.app.state.query_workflow
    thread_id = uuid4().hex
    events = workflow.run(
        _initial_state(payload),
        thread_id=thread_id,
        stream=True,
        stream_mode=["messages", "updates"],
    )
    return _stream_response(workflow, events, payload.session_id, thread_id, "正在识别商品和查询意图")


@router.post("/confirm", response_model=ChatResponse, responses={200: {"content": SSE_CONTENT}}, summary="确认商品并恢复查询")
def confirm(payload: ConfirmRequest, request: Request):
    workflow = request.app.state.query_workflow
    try:
        result = workflow.resume(
            thread_id=payload.thread_id,
            selections=payload.selections,
            session_id=payload.session_id,
            stream=payload.stream,
            stream_mode=["messages", "updates"],
        )
        if payload.stream:
            return _stream_response(workflow, result, payload.session_id, payload.thread_id, "正在恢复原始查询")
        return _chat_response(result, bool(result.get("__interrupt__")))
    except Exception as exc:
        raise _http_error(exc) from exc


@router.get("/history/{session_id}", response_model=HistoryResponse, summary="获取会话历史")
def history(
        session_id: str,
        limit: Annotated[int, Query(ge=1, le=100)] = 50,
        offset: Annotated[int, Query(ge=0)] = 0,
):
    from utils.mongo_history_utils import get_recent_messages

    try:
        messages = get_recent_messages(session_id, limit + 1, offset=offset, raise_on_error=True)
        has_more = len(messages) > limit
        return HistoryResponse(
            session_id=session_id,
            messages=messages[-limit:],
            limit=limit,
            offset=offset,
            has_more=has_more,
        )
    except Exception as exc:
        raise _http_error(exc) from exc
