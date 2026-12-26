# 尚硅谷-掌柜智库项目
> 其是关于RAG的相关项目，所使用的技术语言是python

## 后端服务

在项目 Python 环境中安装接口及检查点依赖，然后启动服务。

```bash
pip install -r requirements-api.txt
python main.py
```

Swagger 接口文档：http://127.0.0.1:8000/docs

- `POST /api/chat`：普通问答，提交 `session_id` 和 `query`。
- `POST /api/chat/stream`：SSE 问答，使用相同请求字段。
- `POST /api/chat/confirm`：提交 `session_id`、`thread_id` 和 `selections` 恢复查询，可设置 `stream: true`。
- `GET /api/chat/history/{session_id}`：获取按时间排序的历史消息，支持 `limit`、`offset`。
- `POST /api/knowledge/import`：使用 multipart/form-data 的 `file` 字段上传 PDF 或 UTF-8 Markdown。

SSE 事件包括 `status`、`delta`、`references`、`clarification`、`done`、`error`。其中 `clarification`、`done` 和 `error` 为终止事件。收到 `clarification` 后，前端保存 `thread_id` 和候选项，通过确认接口恢复查询。

可通过 `.env` 中的 `API_CORS_ORIGINS`（逗号分隔）配置前端来源，通过 `KB_MAX_UPLOAD_BYTES` 配置上传大小上限（默认 200 MiB）。文档上传的临时处理文件会在请求结束后清理。

## 前端工作台

后端启动后，在另一个终端运行：

```bash
cd frontend
npm install
npm run dev
```

浏览器访问 http://127.0.0.1:5173 。开发代理默认连接 `http://127.0.0.1:8000`，可通过 `KB_API_TARGET` 修改代理目标。

页面支持流式问答、商品候选确认、引用来源展开、历史消息分页和文档导入。浏览器保存会话列表，消息正文及待确认任务从 MongoDB 恢复。

执行 `npm run build` 进行 TypeScript 检查并生成 `frontend/dist`。部署时可让同源服务器代理 `/api`，也可在构建前设置 `VITE_API_BASE_URL` 指向后端地址。