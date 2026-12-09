from pathlib import Path

from processor.import_processor import StateFieldError, FileProcessingError, ValidationError
from processor.import_processor.base import BaseNode
from processor.import_processor.state import ImportGraphState


class NodeEntry(BaseNode):
    """
    入口节点：任务分发
    """

    name = "node_entry"


    def process(self, state: ImportGraphState):
        """
        需要实现下面的任务
        1. 接收状态：获取`import_file_path`
        2. 判断类型：检查文件后缀是`.pdf`还是`.md`
        3. 设置标记：更新state中的`is_pdf_read_enabled/pdf_path`或`is_md_read_enabled/md_path`,供主图路由使用
        4. 提取标签：从文件名中提取`file_tile`,后续作为元数据
        :param state:
        :return:
        """
        import_file_path=state.get('import_file_path')

        # 校验路径是否存在
        if not import_file_path:
            raise StateFieldError("import_file_path")

        import_file_path_obj=Path(import_file_path)
        # 校验文件是否存在
        if not import_file_path_obj.exists():
            raise FileProcessingError(f"文件{import_file_path_obj.name}不存在")

        # 根据后缀名去设置状态值
        if import_file_path_obj.suffix == ".pdf":
            state["is_pdf_read_enabled"]=True
            state["pdf_path"]=import_file_path
        elif import_file_path_obj.suffix == ".md":
            state["is_md_read_enabled"]=True
            state["md_path"]=import_file_path
        else:
            raise ValidationError(f"该文件后缀格式{import_file_path_obj.suffix}不支持")

        # 获取上传文件的标题，更新到state中，后续有用
        state["file_title"]=import_file_path_obj.stem

        return state
