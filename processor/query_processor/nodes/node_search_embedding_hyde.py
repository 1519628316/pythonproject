from config.milvus_config import milvus_config
from processor.query_processor.base import NodeBase
from processor.query_processor.state import QueryGraphState
from tool.logger import logger
from utils.embedding_utils import generate_embeddings
from utils.milvus_utils import create_hybrid_search_requests, get_milvus_client, hybrid_search

"""
HyDe(Hypothetical Document Embeddings,“假设文档向量化”)是一种让检索更"聪明"的技巧。当用户只给出
一句短问题时，系统先不急着去向量库里硬搜，而是先让大模型“脑补”出一段可能的答案或相关描述--就想先写一段
“假象的说明书”。这段文字通常更具体、更想一篇小文档，包含更多关键词、背景和表达式。接着，把这段“假象文档”
做成向量，再拿它去向量库中找相似内容。结果往往比直接拿一句短问题去做向量检索更准，因为检索时用的是更
“饱满”的语义信号。
"""

class NodeSearchEmbeddingHyde(NodeBase):
    """
    节点功能：HyDE (Hypothetical Document Embedding)
    先让 LLM 生成假设性答案，再对答案进行向量检索，提高召回率。
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_search_embedding_hyde"

    def process(self, state: QueryGraphState) -> QueryGraphState:
        """
        节点逻辑
        :param state: 工作流状态对象
        :return: 更新后的状态对象
        """
        logger.info(f"【{self.name}】节点逻辑")

        # 1. 用户问题和已经确认商品名
        rewritten_query=state.get("rewritten_query")
        item_names=state.get("item_names")

        try:
            # 2. 生成假设性文档
            hyde_doc=self._step_1_create_hyde_doc(rewritten_query)

            # 3. 用"重写问题+假设文档检索切片"
            res = self._step_2_search_embedding_hyde(
                rewritten_query=rewritten_query,
                hyde_doc=hyde_doc,
                item_names=item_names
            )

            # 4. 结果封装
            return {
                "hyde_embedding_chunks":res,
                "hyde_doc":hyde_doc,
            }

        except Exception as e:
            logger.exception(f"假设性文档向量搜索失败: {e}")
            return {}

    def _step_1_create_hyde_doc(self, rewritten_query: str) -> str:
        """
        阶段1：利用大模型根据用户查询生成假设性文档（Hypothetical Document）。
        HyDE的核心在于：利用LLM生成一个“虚构但相关”的文档，用该文档的向量去检索真实的文档，
        从而缓解短查询（Query）与长文档（Document）在语义空间不匹配的问题。

        :param rewritten_query: 用户改写后的查询语句
        :return: LLM生成的假设性文档内容
        """
        logger.info(f"node_name:{self.name}-步骤1: 开始生成假设性文档")

        try:
            from utils.llm_utils import get_llm_client
            llm = get_llm_client()
            from processor.prompt.search_embedding_hyde import HYDE_PROMPT
            hyde_prompt = HYDE_PROMPT.format(rewritten_query=rewritten_query)
            hyde_doc = llm.invoke(hyde_prompt).content
            return hyde_doc

        except Exception as e:
            logger.exception(f"步骤1: 生成假设文档失败: {e}")
            raise e

    def _step_2_search_embedding_hyde(
            self,
            rewritten_query: str,
            hyde_doc: str,
            item_names=None
    ):
        """
        阶段2：利用“重写问题 + 假设性文档”生成 embedding，并到向量库检索切片。

        :param rewritten_query: 改写后的查询
        :param hyde_doc: Step 1 生成的假设性文档
        :param item_names: 商品名称列表，用于元数据过滤 (item_name in [...])
        :return: 检索结果列表
        """

        try:
            # 1、拼接查询与假设文档，形成更丰富的语义上下文
            # 这里把用户问题 + 假设答案拼在一起生成向量，相当于：
            # 既保留了用户的原始意图（rewritten_query）
            # 又增强了语义丰富度（hyde_doc）
            combined_text=rewritten_query+" "+hyde_doc

            # 2. 生成向量 (Dense + Sparse)
            embeddings=generate_embeddings([combined_text])
            dense_vec=embeddings.get("dense")[0]
            sparse_vec=embeddings.get("sparse")[0]

            # 3. 获取Milvus的集合
            collection_name=milvus_config.chunks_collection

            # 4. 处理item_names 中的引号，防止注入或语法错误
            expr=None
            if item_names:
                expr = f'item_name in {item_names}'
                logger.info(f"步骤2: 过滤条件: {expr}")
            else:
                logger.info("步骤2: 未指定商品名过滤，将全库检索")

            # 5. 构造Milvus混合搜索请求对象
            reqs = create_hybrid_search_requests(
                dense_vector=dense_vec,
                sparse_vector=sparse_vec,
                expr=expr,
                limit=10  # 底层检索返回数量（后续会再过滤为5，预留更多结果做重排序）
            )

            # 6. 执行混合向量检索
            logger.info("步骤2: 开始执行Milvus混合检索")
            client = get_milvus_client()
            res = hybrid_search(
                client=client,
                collection_name=collection_name,
                reqs=reqs,
                ranker_weights=(0.8, 0.2),
                output_fields=["chunk_id", "content", "item_name", "title", "file_title"],
            )

            return res[0] if res else []

        except Exception as e:
            logger.error(f"步骤2: 检索过程发生异常: {e}")
            raise e
