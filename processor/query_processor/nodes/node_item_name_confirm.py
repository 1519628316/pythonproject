import json
from typing import Dict, List

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI

from config.milvus_config import milvus_config
from processor.query_processor.base import NodeBase
from processor.query_processor.state import QueryGraphState
from tool.logger import logger
from utils.embedding_utils import generate_embeddings
from utils.milvus_utils import get_milvus_client, create_hybrid_search_requests, hybrid_search
from utils.mongo_history_utils import get_recent_messages, save_chat_message, update_message_item_names
from config.llm_config import lm_config
from processor.prompt.item_name_confirm import ITEM_NAME_EXTRACT_TEMPLATE
from processor.prompt.item_name_confirm import ITEM_NAME_EXTRACT_SYSTEM_PROMPT


## 重点得搞清楚，在MongoDB中是怎么存储历史会话记录的
# 历史会话记录数据结构
# scheme={
#     "sessionid":"string",
#     "role":"string",
#     "text":"string",
#     "rewritten_query":"string", # 改写后的问题
#     "item_names":"list", # 设备名称
#     "ts":"int" # 时间戳
# }

class NodeItemNameConfirm(NodeBase):
    """
    节点功能：确认用户问题中的核心商品名称。
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_item_name_confirm"

    def process(self, state: QueryGraphState) -> QueryGraphState:
        """
        必要参数：session_id、original_query
        更新参数：history、rewritten_query、item_names、answer

        节点逻辑
        :param state: 工作流状态对象
        :return: 更新后的状态对象
        """
        logger.info(f"【{self.name}】节点逻辑")

        # 步骤1：校验参数
        session_id, original_query = self._step_1_validate_param(state)
        logger.info(f"步骤1：参数校验通过")

        # 步骤2：获取历史记录
        history = get_recent_messages(session_id)
        logger.info(f"步骤2：获取到 {len(history)} 条历史消息")
        # 更新状态
        state["history"] = history

        # 步骤3：用户初始消息保存
        message_id = save_chat_message(session_id, "user", original_query, thread_id=state.get("thread_id"))
        state["message_id"] = message_id
        logger.info(f"步骤3：用户消息已初始保存, ID: {message_id}")

        # 步骤4：提取信息
        extract_res = self._step_4_extract_info(original_query, history)
        item_names = extract_res.get("item_names")
        rewritten_query = extract_res.get("rewritten_query", original_query)

        # 更新状态
        state["rewritten_query"] = rewritten_query
        state["item_names"] = item_names

        # 5. & 6. 如果有提取到商品名，进行搜索和对齐
        align_result = {}
        if len(item_names) > 0:
            query_results = self._step_5_vectorize_and_query(item_names)
            align_result = self._step_6_align_item_names(query_results)
        else:
            logger.info("Node: 未提取到商品名，跳过向量检索")

        # 7. 检查确认状态
        state = self._step_7_check_confirmation(state, align_result, history)

        # 8. 写入最终历史
        self._step_8_write_history(state, session_id, rewritten_query, message_id)

        return state

    def _step_1_validate_param(self, state):
        session_id = state.get("session_id")
        if not session_id:
            raise ValueError("核心参数session_id缺失")

        original_query = state.get("original_query")
        if not original_query:
            raise ValueError("核心参数original_query缺失")

        return session_id, original_query

    def _step_4_extract_info(self, query, history) -> Dict:
        """
        利用LLM从当前问题以及历史会话中提取出主要询问的商品名称item_names（可多个，JSON列表形式）
        若商品名不够明确则返回空列表，同时根据上下文重新改写问题，保证问题独立完整
        :param query: 字符串 - 用户当前原始查询问题（如："这个多少钱？"）
        :param history: 列表[字典] - 近期会话历史，每条消息含role/text等字段，
                        格式：[{"role": "user/assistant", "text": "消息内容", "_id": "消息ID"}, ...]
        :return: 字典 - 提取结果，固定包含2个字段，格式：
                 {
                     "item_names": ["商品名1", "商品名2", ...],  # 提取的商品名列表，无则空列表
                     "rewritten_query": "改写后的完整问题"       # 包含商品名的独立问题，无则返回原始query
                 }
        """

        try:
            # 1. 获取llm客户端

            chat_model = ChatOpenAI(
                model=lm_config.item_model,
                api_key=lm_config.api_key,
                base_url=lm_config.base_url,
                temperature=lm_config.llm_temperature,
                # 开启JSON标准输出模式，强制模型返回可解析的json_object
                model_kwargs={
                    "response_format": {"type": "json_object"}
                }
            )

            # 2. 构造历史对话文本，拼接为"角色: 内容"的格式，供LLM做上下文理解
            history_text = ""
            for msg in history:
                role = msg.get("role")
                content = msg.get("text")
                history_text += f"{role}: {content}\n"
                if role == "user" and msg.get("rewritten_query") and msg.get("item_names"):
                    history_text += f"已确认的查询: {msg['rewritten_query']}\n"

            # 3. 处理和动态拼接提示词
            # 为了把大括号当作 “普通字符” 保留下来，用双大括号 {{ 表示普通的左大括号 {，双大括号 }} 表示普通的右大括号 }。

            user_prompt = ITEM_NAME_EXTRACT_TEMPLATE.format(
                history_text=history_text,
                query=query
            )

            # 4. 构造LLM调用的消息列表，包含系统角色（定义助手身份）和用户角色（传入提示词）
            messages = [
                SystemMessage(content=ITEM_NAME_EXTRACT_SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]

            # 5. 调用LLM客户端，发起请求获取结果
            response = chat_model.invoke(messages)
            content = response.content

            # 6. 数据清洗：处理LLM可能返回的代码块格式（如```json ... ```），去除包裹符
            if content.startswith("```json"):
                content = content.replace("```json", "").replace("```", "")

            # 7. 数据解析：将JSON字符串转为字典
            result = json.loads(content)

            # 8. 健壮性处理：确保字段存在
            # 确保返回结果包含item_names字段，无则设为空列表
            if "item_names" not in result:
                result["item_names"] = []
            # 确保返回结果包含rewritten_query字段，无则复用原始查询
            if "rewritten_query" not in result:
                result["rewritten_query"] = query

            # 9. 给item_names 去除空格
            result["item_names"] = [
                name.replace(" ", "").replace("\n", "").replace("\t", "").replace("\r", "")
                for name in result["item_names"]
            ]

            # 10、返回解析后的提取结果
            return result

        except Exception as e:
            # 捕获所有异常（如LLM调用失败、JSON解析失败等），记录错误日志
            logger.error(f"大模型调用异常：{e}")
            # 异常时返回默认结果：空商品名列表+原始查询
            return {"item_names": [], "rewritten_query": query}

    def _step_5_vectorize_and_query(self, item_names: list) -> List[Dict]:
        """
           把分析出的item_names逐个向量化（BGEM3模型），并在Milvus向量数据库(kb_item_names)中执行混合搜索，获取匹配评分
           :param item_names: 列表[字符串] - 步骤4中 提取的商品名列表（如["苹果15", "华为P60"]）
           :return: 列表[字典] - 格式：
            [
                {
                    "extracted_name": "提取的原始商品名",  # 如"苹果15"
                    "matches": [                          # 该商品名的TopN匹配结果，无则空列表
                        {
                            "item_name": "数据库中的商品名",  # Milvus中存储的标准化商品名
                            "score": 0.98                  # 混合搜索的相似度评分（0-1，越高越相似）
                        },
                        ...
                    ]
                },
                ...
            ]
        """
        # 1. 初始化最终返回结果列表，存储每个商品名大向量化查询结果
        results = []

        # 2. 获取Milvus向量数据库的客户端连接对象
        client = get_milvus_client()

        # 3. 校验Milvus客户端连接是否成功
        if not client:
            raise RuntimeError("连接 Milvus 失败，无法确认商品名称")

        # 4. 从环境变量中获取Milvus中存储商品名称向量的集合名
        collection_name = milvus_config.item_name_collection

        # 5. 对所有商品名称批量生产BGEM3向量(稠密+稀疏),相比诸葛生产提升效率
        embeddings = generate_embeddings(item_names)

        # 6. 遍历每个商品名称，逐个执行向量搜索（保证结果与原始商品名一一对应）
        for i in range(len(item_names)):
            try:
                dense_vector = embeddings.get("dense")[i]
                sparse_vector = embeddings.get("sparse")[i]

                # 构造Milvus混合搜索请求对象
                reqs = create_hybrid_search_requests(
                    dense_vector=dense_vector,
                    sparse_vector=sparse_vector,
                    limit=5
                )

                # 执行BGEM3混合向量搜索，获取数据库中的匹配结果和评分
                # 默认配置：稠/稀疏向量权重各0.8/0.2，开启评分归一化（将距离值转为0-1相似度评分）
                search_res = hybrid_search(
                    client=client,
                    collection_name=collection_name,
                    reqs=reqs,
                    ranker_weights=(0.8, 0.2),
                    limit=5,
                    norm_score=True,
                    output_fields=["item_name"]
                )

                # 初始化当前商品名的匹配结果列表，存储匹配到的商品名+对应相似度评分
                matches = []
                # 检验搜索结果是否有效（非空且包含数据，适配Milvus批量搜索格式）
                if search_res is None:
                    raise RuntimeError("Milvus 商品名称检索失败")
                if search_res and len(search_res) > 0:
                    # 遍历当前商品名的Top5匹配结果（search_res[0]为该商品的独立搜索结果集）
                    # 结果是被包装到两层列表中了
                    for hit in search_res[0]:
                        # 提取匹配结果中的商品名和评分，做防KeyError处理（设置默认空字典）
                        # hit格式:
                        """
                         {
                         "id":数据库ID,"distance":相似度评分,"entity":{"item_name":"标准化商品名字}
                         }
                        """
                        matches.append({
                            "item_name": hit.get("entity", {}).get("item_name"),
                            "score": hit.get("distance"),
                        })

                results.append({
                    "extracted_name": item_names[i],
                    "matches": matches
                })
            except Exception as e:
                logger.error(f"查询商品名字 ‘{item_names[i]}’时出错:{e}")
                raise

        return results

    def _step_6_align_item_names(self, query_results) -> dict:
        """根据匹配分数区分已确认商品、待确认候选和未匹配商品。"""
        confirmed_item_names = []
        candidate_groups = {}
        unmatched_items = []

        for result in query_results:
            extracted_name = result["extracted_name"]
            # 同一商品可能出现多条结果，按最高分去重并降序排列。
            scores = {}
            for match in result.get("matches") or []:
                name = match.get("item_name")
                score = match.get("score")
                if name and score is not None:
                    scores[name] = max(score, scores.get(name, score))

            ranked_names = sorted(scores, key=scores.get, reverse=True)
            high = [name for name in ranked_names if scores[name] > 0.75]
            candidates = [name for name in ranked_names if scores[name] >= 0.6]
            normalized_name = "".join(extracted_name.split()).casefold()
            exact = [name for name in high if "".join(name.split()).casefold() == normalized_name]

            if len(exact) == 1:
                confirmed_item_names.append(exact[0])
            elif len(high) == 1:
                confirmed_item_names.append(high[0])
            elif candidates:
                candidate_groups[extracted_name] = (high or candidates)[:5]
            else:
                unmatched_items.append(extracted_name)

        return {
            "confirmed_item_names": list(dict.fromkeys(confirmed_item_names)),
            "options": list(dict.fromkeys(name for names in candidate_groups.values() for name in names)),
            "candidate_groups": candidate_groups,
            "unmatched_items": unmatched_items,
        }

    def _step_7_check_confirmation(self, state, align_result, history):
        """只有全部商品确认后才进入检索，否则返回结构化确认信息。"""
        confirmed = align_result.get("confirmed_item_names", [])
        options = align_result.get("options", [])
        groups = align_result.get("candidate_groups", {})
        unmatched = align_result.get("unmatched_items", [])

        state["item_names"] = confirmed
        state["candidate_items"] = options
        state["candidate_groups"] = groups
        state["selected_items"] = {}
        state["unmatched_items"] = unmatched

        if options:
            questions = [f"「{name}」对应哪个商品：{'、'.join(names)}？" for name, names in groups.items()]
            if unmatched:
                questions.append(f"未找到「{'、'.join(unmatched)}」，请核对商品型号。")
            state["answer"] = "请确认以下商品型号：\n" + "\n".join(questions)
            state["answer_type"] = "clarification"
        elif unmatched or not confirmed:
            if unmatched:
                state["answer"] = f"未找到相关产品：{'、'.join(unmatched)}。请提供准确型号以便我为您查询。"
            else:
                state["answer"] = "请提供您想查询的商品名称或型号。"
            state["answer_type"] = "not_found"
        else:
            # 已确认的会话继续进入检索流程。
            ids_to_update = [str(msg["_id"]) for msg in history if not msg.get("item_names") and msg.get("_id")]
            if ids_to_update:
                update_message_item_names(ids_to_update, confirmed)
            state["answer"] = ""
            state["answer_type"] = "answer"

        return state



    def _step_8_write_history(self, state, session_id, rewritten_query, message_id):
        """更新用户消息，助手消息由答案输出节点统一保存。"""
        save_chat_message(
            session_id=session_id,  # 会话ID，关联所属会话
            role="user",  # 消息角色：用户
            text=state["original_query"],  # 消息内容：用户原始查询
            rewritten_query=rewritten_query,  # 补充step3改写后的完整问题
            item_names=state.get("item_names", []),  # 补充关联的商品名列表
            message_id=message_id,  # 消息ID，指定更新已存在的用户消息
            thread_id=state.get("thread_id"),
        )

        # 返回最终会话状态，供下游节点使用
        return state