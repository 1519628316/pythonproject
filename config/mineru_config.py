# 配置mineru的配置类
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

# 这个是给成员变量自动提供get、set方法
@dataclass  
class MineruConfig:
    base_url:str
    api_token:str

mineru_config = MineruConfig(
    base_url=os.getenv("MINERU_BASE_URL",""),
    api_token=os.getenv("MINERU_API_TOKEN","")
)
