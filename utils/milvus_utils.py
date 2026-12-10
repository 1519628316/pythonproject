from pymilvus import MilvusClient

from config.milvus_config import milvus_config

_milvus_client = None

def get_milvus_client():
    global _milvus_client
    if _milvus_client is not None:
        return _milvus_client

    _milvus_client=MilvusClient(
        url=milvus_config.milvus_url,
    )
    return _milvus_client

def escape_milvus_string(value: str) -> str:
    """
    Milvus数据库过滤表达式中字符串的安全转义函数（防止解析失败）
    作用：
        转义特殊字符（反斜杠、双引号），避免Milvus解析filter时报错
    参数：
        value: 需要转义的原始字符串
    返回：
        str: 转义后的安全字符串
    """
    # 转义反斜杠（\ → \\） 双引号（" → \"） 单引号（' → \'）
    value = value.replace("\\", "\\\\").replace('"', '\\"').replace("'", "\\'")
    return value


def milvus_str_eq(field: str, value: str) -> str:
    """拼出 field == "value"，只转义引号内部，外层双引号不转义。"""
    return f'{field} == "{escape_milvus_string(value)}"'


