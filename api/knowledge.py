from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from processor.import_processor.exceptions import ImportProcessError
from schemas.knowledge import ImportResponse
from tool.logger import logger

router = APIRouter(prefix="/api/knowledge", tags=["知识库管理"])
COPY_CHUNK_SIZE = 1024 * 1024


def _upload_name(filename: str | None) -> str:
    if not filename or not filename.strip() or any(char in filename for char in "/\\") or any(ord(char) < 32 for char in filename):
        raise HTTPException(status_code=400, detail="文件名无效")
    path = Path(filename)
    suffix = path.suffix.lower()
    if suffix not in (".pdf", ".md"):
        raise HTTPException(status_code=415, detail="仅支持 PDF 和 Markdown 文件")
    if not path.stem.strip() or len(path.stem.encode("utf-8")) > 100:
        raise HTTPException(status_code=400, detail="文件标题不能为空或超过 100 字节")
    return f"{path.stem}{suffix}"


def _save_upload(upload: UploadFile, destination: Path, max_bytes: int) -> None:
    if upload.size is not None and upload.size > max_bytes:
        raise HTTPException(status_code=413, detail="文件超过上传大小限制")
    total_bytes = 0
    with destination.open("wb") as output:
        while chunk := upload.file.read(COPY_CHUNK_SIZE):
            if total_bytes == 0 and destination.suffix == ".pdf" and b"%PDF-" not in chunk[:1024]:
                raise HTTPException(status_code=400, detail="文件内容不是有效的 PDF")
            total_bytes += len(chunk)
            if total_bytes > max_bytes:
                raise HTTPException(status_code=413, detail="文件超过上传大小限制")
            output.write(chunk)
    if total_bytes == 0:
        raise HTTPException(status_code=400, detail="上传文件不能为空")


@router.post("/import", response_model=ImportResponse, summary="上传文档并导入知识库")
def import_document(request: Request, file: Annotated[UploadFile, File(description="PDF 或 UTF-8 Markdown 文档")]):
    task_id = uuid4().hex
    try:
        filename = _upload_name(file.filename)
        with TemporaryDirectory(prefix=f"kb-import-{task_id}-") as work_dir:
            destination = Path(work_dir) / filename
            _save_upload(file, destination, request.app.state.max_upload_bytes)
            state = {
                "task_id": task_id,
                "import_file_path": str(destination),
                "file_dir": work_dir,
            }
            if destination.suffix == ".md":
                try:
                    state["md_content"] = destination.read_text(encoding="utf-8-sig")
                except UnicodeDecodeError as exc:
                    raise HTTPException(status_code=400, detail="Markdown 文件必须使用 UTF-8 编码") from exc
                if not state["md_content"].strip():
                    raise HTTPException(status_code=400, detail="Markdown 文档内容不能为空")

            # 现有导入流程会清理同标题旧数据，串行导入避免同一实例并发覆盖。
            with request.app.state.import_lock:
                result = request.app.state.import_workflow.run(state)

            chunks = result.get("chunks") or []
            if not chunks or any(not chunk.get("chunk_id") for chunk in chunks):
                raise ImportProcessError("文档导入未返回已入库的切片")
            return ImportResponse(
                task_id=task_id,
                file_name=file.filename,
                file_title=result["file_title"],
                item_name=result["item_name"],
                chunk_count=len(chunks),
            )
    except HTTPException:
        raise
    except ImportProcessError as exc:
        logger.exception("知识库导入失败，task_id=%s", task_id)
        raise HTTPException(status_code=502, detail={"message": "文档导入失败", "task_id": task_id}) from exc
    except Exception as exc:
        logger.exception("知识库导入异常，task_id=%s", task_id)
        raise HTTPException(status_code=500, detail={"message": "文档导入异常", "task_id": task_id}) from exc
    finally:
        file.file.close()
