from collections.abc import Iterator
from contextlib import contextmanager
from threading import Lock
from uuid import uuid4

from dotenv import load_dotenv
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.constants import END
from langgraph.graph import StateGraph
from langgraph.types import Command

from processor.query_processor.exceptions import QueryBusyError, QueryConflictError, QueryNotFoundError
from processor.query_processor.nodes.node_answer_output import NodeAnswerOutput
from processor.query_processor.nodes.node_item_name_confirm import NodeItemNameConfirm
from processor.query_processor.nodes.node_item_selection import NodeItemSelection
from processor.query_processor.nodes.node_rerank import NodeRerank
from processor.query_processor.nodes.node_rrf import NodeRrf
from processor.query_processor.nodes.node_search_embedding import NodeSearchEmbedding
from processor.query_processor.nodes.node_search_embedding_hyde import NodeSearchEmbeddingHyde
from processor.query_processor.nodes.node_web_search_mcp import NodeWebSearchMcp
from processor.query_processor.state import QueryGraphState
from tool.logger import logger
from utils.mongo_history_utils import get_history_mongo_tool

# 初始化环境变量（类加载前执行，保证全局生效）
load_dotenv()
class KBQueryWorkflow:
    """
    知识库查询工作流类
    封装LangGraph工作流的构建、编译、执行逻辑，支持自定义配置和多实例运行
    """
    def __init__(self, checkpointer: BaseCheckpointSaver | None = None):
        """初始化工作流并配置用于中断恢复的检查点存储。"""
        if checkpointer is None:
            mongo = get_history_mongo_tool()
            checkpointer = MongoDBSaver(
                client=mongo.client,
                db_name=mongo.db_name,
                checkpoint_collection_name="query_checkpoints",
                writes_collection_name="query_checkpoint_writes",
            )
        self.checkpointer = checkpointer
        self._lock = Lock()
        self._active_threads: set[str] = set()
        # 1. 初始化LangGraph状态图
        self.workflow = StateGraph(QueryGraphState)
        # 2. 初始化所有业务节点（实例属性，支持多实例隔离）
        self._init_nodes()
        # 3. 注册节点到工作流
        self._register_nodes()
        # 4. 设置入口和路由规则
        self._setup_routes()
        # 5. 编译工作流（懒加载，首次执行时编译）
        self._compiled_app = None

    def _init_nodes(self):
        """初始化所有业务节点（私有方法，封装节点创建逻辑）"""
        self.node_item_name_confirm = NodeItemNameConfirm()
        self.node_item_selection = NodeItemSelection()
        self.node_search_embedding = NodeSearchEmbedding()
        self.node_search_embedding_hyde = NodeSearchEmbeddingHyde()
        self.node_web_search_mcp = NodeWebSearchMcp()
        self.node_rrf = NodeRrf()
        self.node_rerank = NodeRerank()
        self.node_answer_output = NodeAnswerOutput()

    def _register_nodes(self):
        """注册所有节点到工作流（私有方法，统一管理节点注册）"""
        # 节点标识与实例属性名保持一致，便于维护
        self.workflow.add_node("node_item_name_confirm", self.node_item_name_confirm)  # 确认主体
        self.workflow.add_node("node_item_selection", self.node_item_selection)  # 等待用户选择
        self.workflow.add_node("node_multi_search", lambda x: x)  # 虚拟节点：多路搜索分叉点（状态不变）
        self.workflow.add_node("node_search_embedding", self.node_search_embedding)  # 向量搜索
        self.workflow.add_node("node_search_embedding_hyde", self.node_search_embedding_hyde)  # 假设性答案向量搜索
        self.workflow.add_node("node_web_search_mcp", self.node_web_search_mcp)  # 联网搜索
        self.workflow.add_node("node_join", lambda x: {})  # 虚拟节点：多路搜索合并点
        self.workflow.add_node("node_rrf", self.node_rrf)  # 排序
        self.workflow.add_node("node_rerank", self.node_rerank)  # 重排
        self.workflow.add_node("node_answer_output", self.node_answer_output)  # 生成

        # 虚拟节点的作用：作为流程的「分叉 / 合并中转站」，解决多分支流程的组织问题，本身无业务逻辑；
        # lambda x:x 含义：接收 state 并原样返回，是最轻便的 “无逻辑传递” 方式；
        # 普通函数替换：定义 def 函数名(state): return state 即可完全等价，优势是易扩展、易调试；

    def _route_after_item_name_confirm(self, state: QueryGraphState) -> str:
        """有待输出的提示时先输出，否则进入检索。"""
        return "node_answer_output" if state.get("answer") else "node_multi_search"

    def _setup_routes(self):
        """设置工作流路由规则"""
        # 1、设置入口节点
        self.workflow.set_entry_point("node_item_name_confirm")

        # 2、注册条件路由边
        self.workflow.add_conditional_edges(
            "node_item_name_confirm",
            self._route_after_item_name_confirm,
            {
                "node_answer_output": "node_answer_output",
                "node_multi_search": "node_multi_search"
            }
        )

        # 确认提示先由输出节点保存，再进入无副作用的中断节点。
        self.workflow.add_conditional_edges(
            "node_answer_output",
            lambda state: "node_item_selection" if state.get("answer_type") == "clarification" else END,
            {"node_item_selection": "node_item_selection", END: END},
        )
        self.workflow.add_conditional_edges(
            "node_item_selection",
            self._route_after_item_name_confirm,
            {"node_answer_output": "node_answer_output", "node_multi_search": "node_multi_search"},
        )

        # 3. 并发执行搜索
        self.workflow.add_edge("node_multi_search", "node_search_embedding")
        self.workflow.add_edge("node_multi_search", "node_search_embedding_hyde")
        self.workflow.add_edge("node_multi_search", "node_web_search_mcp")

        # 4. 多路搜索结果合并
        self.workflow.add_edge("node_search_embedding", "node_join")
        self.workflow.add_edge("node_search_embedding_hyde", "node_join")
        self.workflow.add_edge("node_web_search_mcp", "node_join")

        # 5. 合并 -> 排序 -> 重排 -> 生成 -> 结束
        self.workflow.add_edge("node_join", "node_rrf")
        self.workflow.add_edge("node_rrf", "node_rerank")
        self.workflow.add_edge("node_rerank", "node_answer_output")

    def compile(self):
        """编译带检查点存储的工作流，同一实例复用已编译的图。"""
        with self._lock:
            if self._compiled_app is None:
                self._compiled_app = self.workflow.compile(checkpointer=self.checkpointer)
            return self._compiled_app

    def run(
            self,
            initial_state: QueryGraphState,
            stream: bool = False,
            stream_mode: str | list[str] = "updates",
            *,
            thread_id: str | None = None,
    ) -> QueryGraphState | Iterator:
        """开始独立查询；中断时可通过返回的 thread_id 恢复。"""
        thread_id = thread_id or initial_state.get("thread_id") or uuid4().hex
        return self._execute({**initial_state, "thread_id": thread_id}, thread_id, stream, stream_mode)

    def resume(
            self,
            thread_id: str,
            selections: str | dict[str, str],
            stream: bool = False,
            stream_mode: str | list[str] = "updates",
            *,
            session_id: str | None = None,
    ) -> QueryGraphState | Iterator:
        """确认商品并恢复原查询；传入 session_id 可校验会话归属。"""
        if not thread_id:
            raise ValueError("thread_id 不能为空")
        return self._execute(Command(resume=selections), thread_id, stream, stream_mode, session_id)

    @contextmanager
    def _prepare_execution(self, graph_input, thread_id: str, session_id: str | None):
        # 同一工作流实例中，每个 thread 同时只允许一次执行，避免重复确认。
        with self._lock:
            if thread_id in self._active_threads:
                raise QueryBusyError("该查询正在执行，请勿重复提交")
            self._active_threads.add(thread_id)
        try:
            app = self.compile()
            config = {"configurable": {"thread_id": thread_id}}
            snapshot = app.get_state(config)
            if isinstance(graph_input, Command):
                if not snapshot.values:
                    raise QueryNotFoundError("没有可恢复的商品确认任务")
                if session_id is not None and snapshot.values.get("session_id") != session_id:
                    raise QueryNotFoundError("查询不属于当前会话")
                if not snapshot.interrupts or "node_item_selection" not in snapshot.next:
                    raise QueryConflictError("没有可恢复的商品确认任务")
                # 先校验候选项，错误提交不会消耗原来的中断点。
                selections = self.node_item_selection.validate_selection(
                    snapshot.values["candidate_groups"], graph_input.resume
                )
                graph_input = Command(resume=selections)
            elif snapshot.values:
                raise QueryConflictError("thread_id 已存在，请为新查询使用新的 thread_id")
            yield app, config, graph_input
        finally:
            with self._lock:
                self._active_threads.remove(thread_id)

    def _execute(self, graph_input, thread_id, stream, stream_mode, session_id=None):
        if stream:
            def events():
                with self._prepare_execution(graph_input, thread_id, session_id) as (app, config, prepared_input):
                    yield from app.stream(prepared_input, config=config, stream_mode=stream_mode)

            return events()

        with self._prepare_execution(graph_input, thread_id, session_id) as (app, config, prepared_input):
            return app.invoke(prepared_input, config=config)


if __name__ == "__main__":

    # 定义初始状态
    init_state = { "original_query": "admmESINet是什么东西？",
                   "session_id": 1,
                   }



    workflow = KBQueryWorkflow()

    # 打印编译后的图结构
    logger.info(workflow.compile().get_graph().draw_ascii())

    # final_state = workflow.run(init_state)
    # logger.info(final_state)
    # 流式输出
    for chunk in workflow.run(init_state, stream=True):
        logger.warning(chunk)



