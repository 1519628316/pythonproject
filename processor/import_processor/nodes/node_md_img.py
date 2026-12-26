import base64
import os
import time
from collections import deque
from os import error
from pathlib import Path
import re
from typing import Tuple, List, Dict, Deque

from langchain_openai import ChatOpenAI
from minio import Minio
from minio.deleteobjects import DeleteObject

from config.minio_config import minio_config
from processor.import_processor import StateFieldError, FileProcessingError, ImportConfig
from processor.import_processor.base import BaseNode
from processor.import_processor.state import ImportGraphState
from utils.minio_utils import get_minio_client

TargetImage = Tuple[Path, Path, Tuple[str, str]]
"""
TargetImage：(图片文件Path对象, 图片文件夹Path对象, (图片名字, 图片下文))
"""


class NodeMDImg(BaseNode):
    """
    MarkDown图片处理节点：多模态图片理解
    """

    name = "node_md_img"

    def process(self, state: ImportGraphState):
        """
        MD文件图片处理核心节点
        核心流程：
        1. 获取MD内容、文件路径、图片文件夹路径
        2. 扫描图片文件夹，筛选MD中实际引用的支持格式图片
        3. 调用多模态大模型为图片生成内容摘要
        4. 将图片上传至MinIO，替换MD中本地图片路径为MinIO访问URL，并填充图片摘要
        5. 备份原MD文件，保存处理后的新MD文件并更新状态

        :param state: md_path、md_content
        :return: md_path、md_content
        :param state: md_path、md_content
        :return: md_path、md_content
        """

        # 步骤1: 初始化数据，获取MD核心信息
        md_content, md_path_obj, image_dir = self._step1_1_get_content(state)
        if not image_dir.exists():
            self.logger.info("无图片文件夹，跳过图片处理")
            return state

        # 步骤2: 扫描并筛选MD中引用的图片
        target_images = self._step_2_scan_images(md_content, image_dir)
        if not target_images:
            self.logger.warning("未检测到MD中引用了图片，跳过图片处理")
            return state

        # 步骤3：调用多模态大模型生成图片摘要
        summaries = self._step_3_generate_summaries(md_path_obj.stem, target_images)

        # 步骤4: 上传图片至MinIO，替换MD图片路径并填充摘要
        new_md_content = self._step_4_upload_and_replace(md_path_obj.stem, target_images, summaries, md_content)

        # 步骤5: 备份并保存并更新MD文件
        new_md_file_name = self._step_5_backup_new_md_file(state['md_path'], new_md_content)

        # 步骤6: 更新state状态值
        state['md_content'] = new_md_content
        state['md_path'] = new_md_file_name

        return state

    def _step1_1_get_content(self, state):
        """
        从全局状态中提取并初始化MD处理所需核心数据
        :param state: 流程全局状态对象
        :return: 元组（MD文件内容，MD文件路径，图片文件夹路径）
        """

        md_path = state.get('md_path')
        if not md_path:
            raise StateFieldError(field_name='md_path', expected_type=str)

        md_path_obj = Path(md_path)

        if not md_path_obj.exists():
            raise FileProcessingError(message=f"MD文件{md_path_obj.name}不存在")

        md_content = state.get("md_content")
        if not md_content:
            md_content = md_path_obj.read_text(encoding="utf-8-sig")
            state["md_content"] = md_content

        image_dir = md_path_obj.parent / "images"

        return md_content, md_path_obj, image_dir

    def _step_2_scan_images(self, md_content: str, image_dir: Path):
        """
        扫描图片文件夹，过滤出【支持格式+MD中实际引用】的图片，组装处理元数据
        :param md_content: MD文件完整内容
        :param image_dir: 图片文件夹路径对象
        :return: 待处理图片列表，每个元素为（图片文件名，图片完整路径，图片上下文）元组
        """
        target_images = []
        for image_file in image_dir.iterdir():
            file_ext = image_file.suffix.lower()
            if file_ext not in self.config.image_extensions:
                self.logger.warning(f"图片格式不支持，跳过：{image_file}")
                continue

            img_path = str(image_dir / image_file.name)

            context = self._find_image_in_md(md_content, image_file)

            if not context:
                self.logger.warning(f"图片未在MD中引用，跳过处理{image_file}")
                continue

            target_images.append((image_file, image_dir, context))

        return target_images

    def _find_image_in_md(self, md_content: str, image_file: Path, context_len: int = 100) -> Tuple[str, str] | None:
        """
        查找MD内容中指定图片的所有引用位置，并返回每个位置的上下文文本
        :param md_content:
        :param image_file:
        :return:
        """

        # 1、定义正则表达式
        # ![描述](images/文件名.扩展名)
        # r"字符串"：不要将其中的特殊符号进行转义
        # re.escape 转义图片文件名中的特殊字符，避免正则语法错误
        # .* 贪婪匹配 .*? 非贪婪匹配
        pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_file.stem) + r".*?\)")

        # 2、找到1个匹配项即返回
        match = pattern.search(md_content)
        if not match:
            return None  # 没有找到

        # 3、截取匹配位置的上文和下文（防止索引越界）
        start, end = match.span()
        pre_text = md_content[max(0, start - context_len):start]
        post_text = md_content[end:min(len(md_content), end + context_len)]

        # 4、返回上下文元组
        return pre_text, post_text

    def _step_3_generate_summaries(self, doc_stem: str, target_images: List[TargetImage]) -> \
            Dict[
                str, str] | None:
        """
        步骤3：批量为待处理图片生成内容摘要，带API速率限制防止触发大模型限流
        为了避免触发大模型的API速率限制，实现了简单的令牌桶算法
        :param doc_stem: 文档文件名（不含后缀），作为大模型prompt上下文
        :param target_images:
        :return: 图片摘要字典，键：图片文件名，值：图片内容摘要
        """
        summaries = {}

        # 1. 外部初始化双端队列，用于API速率限制，跨循环复用
        request_deque = deque()

        # 2. 循环处理图片
        for img_file, image_dir, context in target_images:
            # 2.1 速率限制 - 让每一次请求都经过这一个限流器
            self._apply_api_rate_limit(request_deque, max_requests=10)

            # 2.2 调用大模型生成图片摘要 - 才进行调用
            summaries[img_file.name] = self._summarize_image(img_file, root_folder=doc_stem, image_content=context)

        return summaries

    def _apply_api_rate_limit(
            self,
            request_times: Deque[float],
            max_requests: int,
            window_seconds: int = 60
    ) -> None:
        """
        通用滑动窗口API速率限制器（抽离为公共工具）
        核心逻辑：维护请求时间戳双端队列，窗口内请求数超上限则自动等待，防止触发第三方API限流

        :param request_times:存储请求时间戳的双端队列，需外部初始化（全局/单例），跨调用复用
        :param max_requests:速率限制窗口内的最大允许请求次数
        :param window_seconds:速率限制滑动窗口时长，默认60秒（1分钟）
        :return: 超出限制时会阻塞等待
        """

        current_time = time.time()

        # 1. 清理滑动窗口外的过期请求时间戳，保证队列仅存窗口内的请求
        while request_times and current_time - request_times[0] >= window_seconds:
            request_times.popleft()

        # 2. 窗口内请求数达上限，计算并阻塞等待剩余时间
        if len(request_times) >= max_requests:
            # 计算需要等待的时长（窗口总时长 - 最早请求已存在的时长）
            sleep_duration = window_seconds - (current_time - request_times[0])
            if sleep_duration > 0:
                self.logger.info(
                    f"触发API速率限制，窗口{window_seconds}秒内最多{max_requests}次，需等待：{sleep_duration:.2f} 秒")
                time.sleep(sleep_duration)
                # 等待后更新当前时间，重新清理过期请求（避免等待期间有请求过期）
                current_time = time.time()
                while request_times and current_time - request_times[0] >= window_seconds:
                    request_times.popleft()

        # 3. 记录当前请求时间戳，加入滑动窗口队列
        request_times.append(current_time)
        self.logger.info(f"API请求时间戳已记录，当前{window_seconds}秒窗口内请求数：{len(request_times)}")

    def _summarize_image(self, image_path: Path, root_folder: str, image_content: Tuple[str, str]) -> str:
        """
         调用多模态大模型总结图片内容。
        :param image_path: 图片本地路径
        :param root_folder: 文档所属文件夹名（提供更多上下文）。
        :param image_content: 图片在文档中的上下文 (前文, 后文)。
        :return:
        """
        with open(image_path, "rb") as image_file:
            base64_image = base64.b64encode(image_file.read()).decode("utf-8")

        try:
            from config.llm_config import lm_config
            chat_model = ChatOpenAI(
                model=lm_config.vl_model,
                api_key=lm_config.api_key,
                base_url=lm_config.base_url,
                temperature=lm_config.llm_temperature
            )
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": f"""这是"{root_folder}"文件中的一张图片，图片上文部分为"{image_content[0]}"，下文部分为"{image_content[1]}"，请用中文简要总结这张图片的内容，用于 Markdown 图片标题。"""
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpg;base64,{base64_image}"
                            }
                        }
                    ]
                }
            ]
            response = chat_model.invoke(messages)
            return response.content.strip().replace("\n", "")

        except Exception as e:
            self.logger.error(f"图像总结失败:{image_path},错误{e}")
            return "图片描述"

    def _step_4_upload_and_replace(self, doc_stem: str,
                                   target_images: List[TargetImage],
                                   summaries: Dict[str, str] | None,
                                   md_content: str) -> str | None:
        """
        步骤 4: 上传图片并合并信息，然后替换 Markdown 中的内容。

        流程：
        1. 确定 MinIO 上的上传目录（按文档名隔离）。
        2. 清理该目录下的旧数据。
        3. 批量上传图片。
        4. 合并“图片摘要”和“图片URL”。
        5. 替换 Markdown 文本中的图片引用。
        :param stem:
        :param target_images:
        :param summaries:
        :return: 图片引用替换后的新MD内容
        """
        # 获取MinIO客户端
        minio_client = get_minio_client()

        # 构造上传目录，去除文件名中的空格
        minio_img_dir = minio_config.img_dir
        upload_dir = f"{minio_img_dir}/{doc_stem}".replace(" ", "")

        # 步骤1: 清理该文档对应的MinIO旧目录
        self._clean_minio_directory(minio_client, upload_dir)

        # 步骤2: 批量上传图片至MinIO，获取URL映射
        urls = self._upload_images_batch(minio_client, upload_dir, target_images)

        # 步骤3: 合并图片摘要和URL，过滤上传失败的图片
        image_info = self._merge_summary_and_url(summaries, urls)

        # 步骤4: 替换MD内容中的本地图片引用为MinIO远程引用
        md_content = self._process_md_file(md_content, image_info)

        return md_content

    def _clean_minio_directory(self, minio_client: Minio, prefix: str):
        """
        幂等性清理：上传前先删除MinIO中指定目录下的旧文件
        防止重名文件导致的内容混淆或垃圾堆积
        :param minio_client: minio客户端
        :param upload_dir: minio目录前缀
        """
        try:
            object_to_delete = minio_client.list_objects(minio_config.bucket_name, prefix=prefix, recursive=True)
            # 构造删除列表
            delete_list = [DeleteObject(obj.object_name) for obj in object_to_delete]
            if delete_list:
                errors = minio_client.remove_objects(minio_config.bucket_name, delete_list)
                for err in errors:
                    self.logger.error(f"删除失败：{err}")
        except Exception as e:
            self.logger.error(f"清理minio目录失败：{e}")

    def _upload_images_batch(self, minio_client, upload_dir, target_images: List[TargetImage]) -> Dict[str, str] | None:
        """
        批量上传待处理图片至Minio，返回图片文件名与访问URL的映射关系
        :param minio_client:
        :param upload_dir: MinIO上传根目录
        :param target_images: 待处理图片列表，其元素为 [ (图片文件名，图片完整路径，图片上下文)]
        :return: 图片URL字典，键：图片文件名，值：MinIO访问URL
        """
        urls = {}
        for img_file, img_path, _ in target_images:
            object_name = f"{upload_dir}/{img_file.name}"
            urls[img_file]=self._upload_to_minio(minio_client,img_file,object_name)
        return urls

    def _upload_to_minio(self, minio_client, img_path:Path, object_name):
        """
        将单张本地图片上传至MinIO对象存储，并返回公网可访问URL
        :param minio_client: 初始化完成的MinIO客户端对象
        :param local_path: 图片本地完整路径
        :param object_name: MinIO中要存储的对象名称
        :return: 图片MinIO访问URL（上传失败返回None）
        """
        try:
            # 上传本地文件至Minio(fput_object:文件刘上传，适合大文件)
            minio_client.fput_object(
                bucket_name=minio_config.bucket_name,
                object_name=object_name,
                file_path=img_path,
                content_type=f"image/{os.path.splitext(img_path)[1][1:]}"
            )

            base_url = f"http://{minio_config.endpoint}/{minio_config.bucket_name}"
            return f"{base_url}/{object_name}"
        except Exception as e:
            self.logger.error(f"图片上传MinIO失败：{img_path}，错误信息：{str(e)}")

    def _merge_summary_and_url(self, summaries, urls):
        """
                合并图片摘要字典和URL字典，过滤掉上传失败无URL的图片
                :param summaries: 图片摘要字典，键：图片文件名，值：内容摘要
                :param urls: 图片URL字典，键：图片文件名，值：MinIO访问URL
                :return: 合并后的图片信息字典，键：图片文件名，值：(摘要, URL)元组
                """
        image_info = {}
        for image_file, summary in summaries.items():
            if url := urls.get(image_file):
                image_info[image_file] = (summary, url)
        return image_info

    def _process_md_file(self, md_content, image_info):
        """
               核心功能：替换MD内容中的本地图片引用为MinIO远程引用
               替换规则：![原描述](本地路径) → ![图片摘要](MinIO访问URL)
               :param md_content: 原始MD文件内容
               :param image_info: 合并后的图片信息字典，键：图片文件名，值：(摘要, URL)
               :return: 替换后的新MD内容
               """

        # 遍历 image_info 字典的每一项：key=图片文件名，value=(摘要, 新URL)
        for image_file, (summary, new_url) in image_info.items():
            # 正则匹配MD图片标签，忽略大小写
            # 正则规则：![任意描述](任意路径+图片文件名+任意后缀)
            # re.escape: 转义图片文件名中的特殊字符，避免正则语法错误
            pattern = re.compile(r"!\[.*?\]\(.*?" + re.escape(image_file) + r".*?\)")

            # 替换匹配内容：使用新摘要作为图片描述，新URL作为图片路径
            # pattern.sub(替换规则, 待替换文本)
            # md_content = ..., 替换后原地更新
            md_content = pattern.sub(lambda m: f"![{summary}]({new_url})", md_content)

        self.logger.info(f"MD文件图片引用替换完成，共替换{len(image_info)}处图片引用")

        return md_content

    def _step_5_backup_new_md_file(self, origin_md_path: str, md_content: str) -> str:
        """
        步骤5：将处理后的MD内容保存为新文件（原文件不变，避免数据丢失）
        新文件命名规则：原文件名 + _new.md（如test.md → test_new.md）
        :param origin_md_path: 原始MD文件完整路径
        :param md_content: 处理后的新MD内容
        :return: 新MD文件的完整路径
        """
        # 构造新文件路径：替换原后缀为 _new.md
        new_md_file_name = os.path.splitext(origin_md_path)[0] + "_new.md"

        # 写入新MD内容（覆盖写入，若文件已存在则更新）
        with open(new_md_file_name, "w", encoding="utf-8") as f:
            f.write(md_content)

        self.logger.info(f"处理后MD文件已保存，新文件路径：{new_md_file_name}")

        return new_md_file_name

