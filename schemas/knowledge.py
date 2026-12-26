from typing import Literal

from pydantic import BaseModel


class ImportResponse(BaseModel):
    status: Literal["completed"] = "completed"
    task_id: str
    file_name: str
    file_title: str
    item_name: str
    chunk_count: int
