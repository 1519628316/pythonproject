from typing import TypedDict, List, Literal

class QueryGraphState(TypedDict):
    """
    查询流程图状态
    包含整个查询流程中传递的所有数据。
    """

    session_id: str  # 会话ID
    thread_id: str  # 单次查询的 LangGraph 检查点 ID
    message_id: str  # 消息ID

    original_query: str  # 用户原始问题

    # 检索过程中的中间数据
    embedding_chunks: list  # 普通向量检索回来的切片
    hyde_embedding_chunks: list  # 已向量化的假设性问题切片
    web_search_docs: list  # 网络搜索回来的文档

    # 排序过程中的数据
    rrf_chunks: list  # RRF 融合排序后的切片
    reranked_docs: list  # 重排序后的最终 Top-K 文档

    # 生成过程中的数据
    prompt: str  # 组装好的 Prompt
    answer: str  # 最终生成的答案
    answer_type: Literal["answer", "clarification", "not_found", "no_context"]
    candidate_items: List[str]  # 供前端选择的候选商品
    candidate_groups: dict[str, List[str]]  # 每个待确认名称对应的候选商品
    selected_items: dict[str, str]  # 用户确认的商品名称对应关系
    unmatched_items: List[str]  # 未匹配到商品的原始名称
    references: list[dict]  # 带引用编号的文档来源
    assistant_message_id: str  # 助手消息的 MongoDB ID

    # 辅助信息
    item_names: List[str]  # 提取出的商品名称
    rewritten_query: str  # 改写后的问题
    history: list  # 历史对话记录
    is_stream: bool  # 是否流式输出