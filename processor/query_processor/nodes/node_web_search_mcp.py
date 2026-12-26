import asyncio
import json

from agents import result
from agents.mcp import MCPServerStreamableHttp

from config.bailian_mcp_config import mcp_config
from processor.query_processor.base import NodeBase
from processor.query_processor.state import QueryGraphState
from tool.logger import logger


class NodeWebSearchMcp(NodeBase):
    """
    节点功能，调用外部搜索引擎补充信息
    """

    # 覆盖基类的 name 属性，标识节点名称
    name: str = "node_web_search_mcp"

    def process(self, state: QueryGraphState) -> QueryGraphState:
        """
        节点逻辑
        :param state: 工作流状态对象
        :return: 更新后的状态对象
        """
        logger.info(f"【{self.name}】节点逻辑")

        query = state.get("rewritten_query", "")
        docs = []
        # 如果没有查询内容，直接返回
        if query:
            try:
                result = asyncio.run(self._mcp_call(query))
                pages = (json.loads(result.content[0].text).get("pages") or []) if result else []
                for item in pages:
                    snippet = (item.get("snippet") or "").strip()
                    url = (item.get("url") or "").strip()
                    title = (item.get("title") or "").strip()
                    if snippet:
                        docs.append({"title": title, "url": url, "snippet": snippet})
                logger.info("MCP 搜索结果: %s", docs)
            except Exception:
                logger.exception("联网搜索失败，继续使用知识库检索结果")

        return {"web_search_docs": docs}

    async def _mcp_call(self, query):
        search_mcp = MCPServerStreamableHttp(
            name="search_mcp",
            params={
                'url': mcp_config.mcp_base_url,
                "headers": {
                    "Authorization": f"Bearer {mcp_config.api_key}",
                },
                "timeout": 10,
            },

            cache_tools_list=True,
            max_retry_attempts=3,
        )

        try:
            await search_mcp.connect()
            result = await search_mcp.call_tool(
                tool_name="bailian_web_search",
                arguments={
                    "query": query,
                    "count": 5
                }
            )
            return result
        finally:
            await search_mcp.cleanup()
