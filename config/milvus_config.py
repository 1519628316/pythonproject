import os

from dotenv import load_dotenv
from pydantic.dataclasses import dataclass

load_dotenv(verbose=True)

@dataclass
class MilvusConfig:
    milvus_url:str
    chunks_collection:str
    item_name_collection:str

milvus_config = MilvusConfig(
    milvus_url=os.getenv("MILVUS_URL",""),
    chunks_collection=os.getenv("CHUNKS_COLLECTION",""),
    item_name_collection=os.getenv("ITEM_NAME_COLLECTION","")
)