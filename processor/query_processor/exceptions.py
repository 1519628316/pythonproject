class QueryNotFoundError(ValueError):
    """查询不存在或不属于当前会话。"""


class QueryConflictError(ValueError):
    """查询当前状态无法接受该操作。"""


class QueryBusyError(RuntimeError):
    """同一查询正在执行。"""


class InvalidSelectionError(ValueError):
    """商品确认值不在候选范围内。"""
