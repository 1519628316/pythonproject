# BGEM3初始化工具

from pymilvus.model.hybrid import BGEM3EmbeddingFunction
from torch.xpu import device

from config.embedding_config import embedding_config
from processor.import_processor.base import setup_logging

setup_logging()

# 模型单例对象，避免重复初始化
_bge_m3_ef=None
def get_bge_m3_ef():
    """
    获取BGE-M3模型单例对象，自动加载环境变量配置
    :return: 初始化完成BGEM3EmbeddingFunction实例
    """
    global _bge_m3_ef
    if _bge_m3_ef is not None:
        return _bge_m3_ef

    # 从环境变量加载配置
    model_name=embedding_config.bge_m3_path
    device=embedding_config.bge_device
    use_fp16=embedding_config.bge_fp16
    # 如果模型没有被提前下载，会自动下载
    _bge_m3_ef=BGEM3EmbeddingFunction(
        model_name=model_name,
        devices=device,
        use_fp16=use_fp16,
    )
    return _bge_m3_ef

def generate_embeddings(texts):
    """
    为文本生成向量嵌入
    :param texts: 要生成嵌入的文本列表
    :return: 包含dense和sparse向量的字典
    """
    model =get_bge_m3_ef()
    embeddings = model.encode_documents(texts)
    processed_sparse=[]
    for i in range(len(texts)):
        sparse_indices = embeddings["sparse"].indices[
            embeddings["sparse"].indptr[i]:embeddings["sparse"].indptr[i + 1]].tolist()
        sparse_data = embeddings["sparse"].data[
            embeddings["sparse"].indptr[i]:embeddings["sparse"].indptr[i + 1]].tolist()
        sparse_dict = {k: v for k, v in zip(sparse_indices, sparse_data)}
        processed_sparse.append(sparse_dict)

    return {
        "dense": [emb.tolist() for emb in embeddings["dense"]],
        "sparse": processed_sparse
    }

"""
上面的作用是将稀疏向量表示1变为表示2
表示1:
indices = [12, 88, 301,  7,  88, 200]     # 所有非零的「列号」首尾相接
data    = [0.21, 0.05, 0.73, 0.40, 0.10, 0.90]  # 对应权重
indptr  = [0, 3, 4, 6]
           │  │  │  └── 句子2 用到下标 4:6
           │  │  └───── 句子1 用到下标 3:4
           │  └──────── 句子0 用到下标 0:3
           └─────────── 从 0 开始
表示2:
[
  {12: 0.21, 88: 0.05, 301: 0.73},  # 句子0
  {7: 0.40},                         # 句子1
  {88: 0.10, 200: 0.90},             # 句子2
]
"""
