# 这是导入流程的主图
import json

from langgraph.constants import END
from langgraph.graph import StateGraph

from processor.import_processor import ImportGraphState, setup_logging
from processor.import_processor.nodes.node_bge_embedding import NodeBGEEmbedding
from processor.import_processor.nodes.node_document_split import NodeDocumentSplit
from processor.import_processor.nodes.node_entry import NodeEntry
from processor.import_processor.nodes.node_import_milvus import NodeImportMilvus
from processor.import_processor.nodes.node_item_name_recognition import NodeItemNameRecognition
from processor.import_processor.nodes.node_md_img import NodeMDImg
from processor.import_processor.nodes.node_pdf_to_md import NodePDFToMD


class KBImportWorkflow:

    def __init__(self, config=None):
        self._compiled_graph = None

    @property
    def graph(self):
        """
        图实例，单例模式
        :return: 图实例
        """
        if self._compiled_graph is None:
            self._compiled_graph = self.build_graph()

        return self._compiled_graph

    @staticmethod
    def router_after_entry( state: ImportGraphState) -> str:
        """
        入口节点后的条件路由函数
        :param state:当前状态
        :return:下一个节点的名称
        """
        if state.get("is_pdf_read_enabled"):
            return "node_pdf_to_md"
        elif state.get("is_md_read_enabled"):
            return "node_md_img"
        else:
            return END

    def build_graph(self):
        """
        创建主图
        :return: 返回图实例
        """
        # 1. 创建图结构
        graph=StateGraph(ImportGraphState)

        # 2. 注册节点 - 注册的是类的实例，而不是类，这样才能调用其内部定义的__call__函数
        graph.add_node("node_entry",NodeEntry())
        graph.add_node("node_pdf_to_md",NodePDFToMD())
        graph.add_node("node_md_img",NodeMDImg())
        graph.add_node("node_doucument_split",NodeDocumentSplit())
        graph.add_node("node_item_name_recognition",NodeItemNameRecognition())
        graph.add_node("node_bge_embedding",NodeBGEEmbedding())
        graph.add_node("node_import_milvus",NodeImportMilvus())

        # 设置入口节点
        graph.set_entry_point("node_entry")

        # 3. 注册边
        #  条件边
        graph.add_conditional_edges(
            "node_entry",
            self.router_after_entry,
            {
                # key:路由函数的返回值，value：节点的名字
                "node_pdf_to_md": "node_pdf_to_md",
                "node_md_img": "node_md_img",
                END:END
            }
        )
        # 顺序边
        graph.add_edge("node_pdf_to_md","node_md_img")
        graph.add_edge("node_md_img","node_doucument_split")
        graph.add_edge("node_doucument_split","node_item_name_recognition")
        graph.add_edge("node_item_name_recognition","node_bge_embedding")
        graph.add_edge("node_bge_embedding","node_import_milvus")
        graph.add_edge("node_import_milvus",END)

        # 4. 编译图
        return graph.compile()

    def run(self, state: ImportGraphState, stream: bool = False):
        """
        运行导入流程的方法
        :param state: 状态
        :param stream: 是否启用流程
        :return: 图执行的结果
        """
        if stream:
            return self.graph.stream(state,stream_mode="values")
        else:
            return self.graph.invoke(state)



# 测试
if __name__ == "__main__":
    # 启动日志
    setup_logging()
    init_state={
        "import_file_path":r"/Users/a/project/论文/straps_net/Straps_net/ADMMESINet.pdf",
        "file_dir":"/Users/a/project/mycode/PythonProject/resource"
    }
    workflow = KBImportWorkflow(init_state)
    workflow.graph.get_graph().print_ascii()

    final_state=workflow.run(init_state,stream=False)
    print(json.dumps(final_state, ensure_ascii=False, indent=4))

