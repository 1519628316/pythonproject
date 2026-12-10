# 测试bge_m3向量获取

from utils.embedding_utils import generate_embeddings

from config.embedding_config import embedding_config
# embedding_config.bge_device="cpu"

embeddings = generate_embeddings(["你好，李安",
                                  "哈哈"])
print(embeddings.get('dense')[0])
print(embeddings.get('sparse')[0])


