from langgraph.types import interrupt

from processor.query_processor.base import NodeBase
from processor.query_processor.exceptions import InvalidSelectionError
from processor.query_processor.state import QueryGraphState
from utils.mongo_history_utils import save_chat_message


class NodeItemSelection(NodeBase):
    """等待用户从候选商品中选择型号，然后继续原始查询。"""

    name = "node_item_selection"

    @staticmethod
    def validate_selection(groups: dict[str, list[str]], selection: str | dict[str, str]) -> dict[str, str]:
        if isinstance(selection, str) and len(groups) == 1:
            selection = {next(iter(groups)): selection}
        if not isinstance(selection, dict) or selection.keys() != groups.keys():
            raise InvalidSelectionError("请为每个待确认商品选择一个型号")
        for name, candidates in groups.items():
            if selection[name] not in candidates:
                raise InvalidSelectionError(f"「{name}」的选择不在候选商品列表中")
        return {name: selection[name] for name in groups}

    def process(self, state: QueryGraphState) -> QueryGraphState:
        groups = state["candidate_groups"]
        payload = {
            "thread_id": state["thread_id"],
            "session_id": state["session_id"],
            "message_id": state["message_id"],
            "assistant_message_id": state["assistant_message_id"],
            "answer_type": "clarification",
            "answer": state["answer"],
            "candidate_items": state["candidate_items"],
            "candidate_groups": groups,
            "item_names": state["item_names"],
            "unmatched_items": state["unmatched_items"],
        }
        # 恢复时 LangGraph 会从本节点开头重新执行，interrupt 前保持无副作用。
        while True:
            selection = interrupt(payload)
            try:
                selected_items = self.validate_selection(groups, selection)
            except ValueError as exc:
                payload = {**payload, "error": str(exc)}
            else:
                break

        item_names = list(dict.fromkeys([*state["item_names"], *selected_items.values()]))
        confirmed_models = "；".join(f"「{name}」指「{item}」" for name, item in selected_items.items())
        rewritten_query = f"{state['rewritten_query']}\n已确认商品型号：{confirmed_models}。"

        # 更新原问题的商品关联。重复恢复本节点时仍更新同一条记录。
        save_chat_message(
            session_id=state["session_id"],
            role="user",
            text=state["original_query"],
            rewritten_query=rewritten_query,
            item_names=item_names,
            message_id=state["message_id"],
            thread_id=state["thread_id"],
            selected_items=selected_items,
        )

        unmatched = state["unmatched_items"]
        answer = ""
        answer_type = "answer"
        if unmatched:
            answer = f"未找到相关产品：{'、'.join(unmatched)}。请提供准确型号以便我为您查询。"
            answer_type = "not_found"

        return {
            "item_names": item_names,
            "rewritten_query": rewritten_query,
            "selected_items": selected_items,
            "candidate_items": [],
            "candidate_groups": {},
            "answer": answer,
            "answer_type": answer_type,
        }
