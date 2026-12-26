import json

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from processor.prompt.answer_output import ANSWER_SYSTEM_PROMPT, ANSWER_USER_PROMPT
from processor.query_processor.base import NodeBase
from processor.query_processor.state import QueryGraphState
from utils.llm_utils import get_llm_client
from utils.mongo_history_utils import save_chat_message


class NodeAnswerOutput(NodeBase):
    """
    节点功能: 答案生成
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_answer_output"

    def process(self, state: QueryGraphState) -> QueryGraphState:
        """生成或直接输出答案，并保存完整的助手消息。"""
        answer = state.get("answer")
        candidate_items = state.get("candidate_items") or []
        candidate_groups = state.get("candidate_groups") or {}
        unmatched_items = state.get("unmatched_items") or []
        references = []
        prompt = ""

        if answer:
            # 商品确认节点已生成的提示可以直接输出。
            answer_type = state.get("answer_type") or "not_found"
        else:
            context, references = self._build_context(state.get("reranked_docs") or [])
            if context:
                answer_type = "answer"
                prompt = ANSWER_USER_PROMPT.format(
                    original_query=state["original_query"],
                    rewritten_query=state.get("rewritten_query") or state["original_query"],
                    item_names="、".join(state.get("item_names") or []),
                    context=json.dumps(context, ensure_ascii=False),
                )
                messages = [SystemMessage(content=ANSWER_SYSTEM_PROMPT)]
                for message in state.get("history") or []:
                    text = message.get("text")
                    if not isinstance(text, str) or not text.strip():
                        continue
                    if message.get("role") == "user":
                        messages.append(HumanMessage(content=text))
                    elif message.get("role") == "assistant":
                        messages.append(AIMessage(content=text))
                messages.append(HumanMessage(content=prompt))

                # LangGraph 的 messages 流式模式会从模型调用中获取文本增量。
                response = get_llm_client().invoke(messages)
                answer = response.content
                if isinstance(answer, list):
                    answer = "".join(
                        block if isinstance(block, str) else block.get("text", "")
                        for block in answer
                    )
                if not isinstance(answer, str) or not answer.strip():
                    raise RuntimeError("大模型未返回有效的答案文本")
            else:
                answer_type = "no_context"
                answer = "暂未检索到足够的参考资料，无法准确回答这个问题。"

        assistant_message_id = save_chat_message(
            session_id=state["session_id"],
            role="assistant",
            text=answer,
            item_names=state.get("item_names") or [],
            answer_type=answer_type,
            references=references,
            candidate_items=candidate_items,
            candidate_groups=candidate_groups,
            unmatched_items=unmatched_items,
            thread_id=state.get("thread_id"),
            selected_items=state.get("selected_items") or {},
        )

        return {
            "answer": answer,
            "answer_type": answer_type,
            "prompt": prompt,
            "references": references,
            "candidate_items": candidate_items,
            "candidate_groups": candidate_groups,
            "unmatched_items": unmatched_items,
            "assistant_message_id": assistant_message_id,
            "thread_id": state.get("thread_id"),
            "selected_items": state.get("selected_items") or {},
        }

    @staticmethod
    def _build_context(docs: list[dict]) -> tuple[list[dict], list[dict]]:
        """为有效文档编号，确保模型上下文与返回的引用一一对应。"""
        context = []
        references = []
        for doc in docs:
            content = doc.get("content")
            if not isinstance(content, str) or not content.strip():
                continue
            reference = {
                "id": len(references) + 1,
                "source": doc.get("source"),
                "title": doc.get("title") or doc.get("file_title") or doc.get("item_name"),
                "file_title": doc.get("file_title"),
                "item_name": doc.get("item_name"),
                "chunk_id": doc.get("chunk_id"),
                "url": doc.get("url"),
            }
            references.append(reference)
            context.append({**reference, "content": content.strip()})
        return context, references