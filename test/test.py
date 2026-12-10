from utils.milvus_utils import escape_milvus_string

part=[
    "你好",
    "我是谁",
    "我是大帅哥"
]

output="\n\n".join(part).strip()
print(output)


test1="nihao'w'\n"
value=escape_milvus_string(test1)
print(value)
