# 尚硅谷-掌柜智库项目

掌柜智库是一个面向商品知识与产品资料的 RAG（Retrieval-Augmented Generation，检索增强生成）问答系统。项目支持将商品说明书、产品手册等文档导入知识库，通过商品名称识别、多路检索、融合排序和大模型生成回答用户问题，并提供可追溯的参考资料。

项目采用前后端分离架构。前端提供中文聊天工作台，后端通过 FastAPI 暴露 HTTP 和 SSE 接口，LangGraph 负责文档导入与知识库查询流程编排。Milvus 保存文档及商品名称向量，MongoDB 保存历史会话与查询检查点，MinIO 保存文档中的图片资源。

快速入口：[环境准备](#5-环境准备) · [前后端启动命令](#6-前后端启动命令) · [后端接口](#7-后端接口)

## 1. 主要功能

- **知识库导入**：支持 PDF 和 UTF-8 Markdown 文件上传，自动解析文档、处理图片、切分文本、识别商品名称并生成向量，将商品与文档片段写入 Milvus。
- **多轮知识库问答**：读取 MongoDB 中的历史消息，结合上下文识别查询主体、改写问题，并根据商品名称检索相关资料。
- **商品型号确认**：面对多个相似商品时返回候选列表，支持同时确认多个商品；通过 LangGraph `interrupt()` 暂停查询，选择完成后使用 `Command(resume=...)` 继续原问题。
- **多路召回**：并行执行普通混合向量检索、HyDE 假设文档检索和百炼 MCP 联网搜索。
- **融合与精排**：使用 RRF（Reciprocal Rank Fusion，倒数排名融合）对本地召回结果去重排序，结合网络搜索结果进行 Rerank，并通过得分差距动态选择上下文。
- **答案生成及引用**：根据历史会话和检索资料生成 Markdown 回答，保留本地文档片段及网络链接等引用信息。
- **流式交互**：通过 SSE 传输检索进度、答案文本增量、商品确认信息和最终结果，支持前端停止接收流式回答。
- **持久化与恢复**：使用 MongoDB 持久化聊天消息及 LangGraph 检查点，允许服务重启后恢复已暂停的商品确认任务。
- **前端工作台**：支持新建对话、切换会话、历史分页、商品候选选择、引用展开、复制回答以及拖拽或选择文件导入，适配桌面与移动端。

## 2. 技术栈

### 后端与 RAG

- Python 3.11、FastAPI、Uvicorn、Pydantic
- LangGraph、LangChain、OpenAI 兼容的大模型接口
- BGE-M3（稠密向量 + 稀疏向量）、PyTorch、FlagEmbedding
- Milvus 混合检索、RRF 融合排序、DashScope TextReRank
- MinerU PDF 解析、百炼 MCP 联网搜索
- MongoDB、PyMongo、LangGraph MongoDBSaver、MinIO

### 前端

- React 19、TypeScript、Vite 6
- Lucide React 图标、React Markdown、Remark GFM
- Fetch API、SSE 流式请求、LocalStorage 会话列表

## 3. 项目结构

```text
PythonProject/
├── main.py                       # FastAPI 应用入口
├── api/
│   ├── chat.py                   # 问答、SSE、商品确认、历史记录接口
│   └── knowledge.py              # 文档上传与知识库导入接口
├── schemas/                      # HTTP 请求与响应模型
├── config/                       # 模型、数据库和外部服务配置
├── processor/
│   ├── import_processor/         # LangGraph 文档导入工作流
│   │   ├── main_graph.py
│   │   ├── state.py
│   │   └── nodes/
│   ├── query_processor/          # LangGraph 知识库查询工作流
│   │   ├── main_graph.py
│   │   ├── state.py
│   │   └── nodes/
│   └── prompt/                   # 商品识别、HyDE、答案生成提示词
├── utils/                        # LLM、Embedding、数据库等公共工具
├── tool/                         # 日志工具
├── frontend/
│   ├── src/
│   │   ├── App.tsx                # 聊天工作台页面
│   │   ├── api.ts                 # HTTP 与 SSE 客户端
│   │   ├── useWorkspace.ts        # 多会话与流式消息状态
│   │   └── components/            # 消息、商品确认、文档上传组件
│   ├── package.json
│   ├── package-lock.json
│   └── vite.config.ts
├── requirements-api.txt           # FastAPI 接口依赖
├── requirements-checkpoint.txt    # MongoDB 检查点适配器依赖
├── test/                          # 开发测试脚本
└── README.md
```

## 4. 核心工作流

### 4.1 文档导入

工作流入口为 [`KBImportWorkflow`](processor/import_processor/main_graph.py)。

1. `node_entry` 检查文件路径、类型和导入参数，根据 PDF 或 Markdown 类型选择处理分支。
2. `node_pdf_to_md` 调用 MinerU 解析 PDF，下载并解压解析结果，获得 Markdown 文档。直接上传 Markdown 时跳过此节点。
3. `node_md_img` 处理 Markdown 中的图片，使用视觉模型生成图片描述，将图片上传至 MinIO 并更新正文引用。
4. `node_doucument_split`（源码中的节点名）按文档标题层级和文本长度切分，保留片段标题及来源文件等信息。
5. `node_item_name_recognition` 根据文档内容识别商品名称，对商品名称生成向量并写入商品名称集合。
6. `node_bge_embedding` 使用 BGE-M3 为文档片段生成稠密向量与稀疏向量。
7. `node_import_milvus` 将片段及其向量批量写入 Milvus，回填 `chunk_id`，返回导入结果。

首次导入会按配置创建所需 Milvus 集合及索引。文档片段按文件标题清理旧数据后重新写入，商品名称集合按商品名称去重。HTTP 上传使用独立临时目录，处理结束后清理临时文件。

### 4.2 知识库查询

工作流入口为 [`KBQueryWorkflow`](processor/query_processor/main_graph.py)。

**商品名称识别与确认**

`node_item_name_confirm` 读取会话历史并保存用户提问，通过 LLM 提取商品名称和改写查询，再利用 Milvus 商品名称向量集合匹配实际型号。

- 匹配分数大于 0.75 的结果属于高置信度候选。存在唯一高置信度精确名称匹配或仅有一个高置信度结果时自动确认。
- 多个高置信度候选且无唯一精确匹配时，或不存在高置信度候选但存在分数大于等于 0.6 的候选时，返回最多五个排序后的候选型号。
- 需要确认时，答案输出节点先保存确认提示，再进入 `node_item_selection` 中断等待用户选择。
- 存在无法匹配的商品时提示用户核对型号，避免对未完整确认的商品执行检索。

**三路并行检索**

- `node_search_embedding`：将改写后的问题向量化，在已确认商品范围内执行稠密与稀疏向量混合查询。
- `node_search_embedding_hyde`：让 LLM 生成假设性文档，再将假设文档向量化，以增强本地知识库召回。
- `node_web_search_mcp`：通过百炼 MCP 查询网络资料，获取标题、内容摘要和链接。

**文档融合及答案生成**

- `node_rrf`：依据 `chunk_id` 对普通向量检索和 HyDE 检索结果去重，并累加排名倒数得分，默认 RRF 平滑参数为 60。
- `node_rerank`：合并 RRF 与联网检索结果，通过 DashScope TextReRank 精确打分排序。利用相邻文档得分的绝对差和相对差动态截取上下文，最多保留 10 条，有足够文档时至少保留 3 条。
- `node_answer_output`：组装原始问题、改写问题、历史消息和精排文档，调用 LLM 生成带引用编号的回答。商品确认提示和无资料提示也由此节点统一输出并保存。

### 4.3 人工确认与断点恢复

- `session_id` 标识一次聊天会话，可以包含多个查询任务。
- `thread_id` 标识一次独立的 LangGraph 查询，关联对应检查点。
- `message_id` 和 `assistant_message_id` 分别标识 MongoDB 中的用户消息和助手消息。

查询图默认使用 `MongoDBSaver`。当用户需要选择商品时，暂停节点的状态会写入 MongoDB，HTTP 请求或 SSE 连接可以正常结束。前端提交 `thread_id`、`session_id` 及选择的商品后，后端校验会话归属及候选项，通过 `Command(resume=...)` 恢复原查询，更新原用户消息的商品关联，并继续检索和生成回答。

同一工作流实例内通过执行锁限制同一 `thread_id` 并发执行。恢复时使用原始问题和已有状态，商品识别和初始用户消息写入无需重新执行。已完成的任务不能再次确认。

### 4.4 数据存储

- **MongoDB**：`chat_message` 保存用户、助手消息及引用来源；`query_checkpoints` 保存 LangGraph 状态快照；`query_checkpoint_writes` 保存检查点中间写入。工作流初始化时自动创建检查点集合与索引。
- **Milvus**：`ITEM_NAME_COLLECTION` 保存商品名称及向量，`CHUNKS_COLLECTION` 保存文档片段、来源标题、商品名称和稠密、稀疏向量。
- **MinIO**：保存解析文档的图片资源，Markdown 正文使用图片链接与模型生成的描述。
- **浏览器 LocalStorage**：保存本地会话列表和当前会话 ID。消息正文及待确认查询从 MongoDB 恢复。

## 5. 环境准备

### 5.1 运行环境

- Python 3.11（现有 Conda 环境名为 `knowledge_base`）。
- Node.js 20 或更新版本，以及 npm。
- 可访问的 MongoDB、Milvus 和 MinIO 服务。
- 可用的 OpenAI 兼容 LLM、视觉模型、DashScope TextReRank、百炼 MCP 和 MinerU API。
- BGE-M3 模型文件或可访问的模型下载源。首次使用尚未缓存的模型时需要下载模型。

### 5.2 安装 Python 依赖

在项目根目录，使用现有环境时执行：

```bash
conda activate knowledge_base
python -m pip install -r requirements-api.txt
```

首次搭建新环境时，可参考以下命令安装完整业务所需的主要依赖。`requirements-api.txt` 包含 FastAPI、Uvicorn、文件上传及 MongoDB 检查点适配器，其他 RAG 依赖需要一并安装。PyTorch 版本应根据本机操作系统和 CPU/GPU 支持选择。

```bash
conda create -n knowledge_base python=3.11 -y
conda activate knowledge_base
python -m pip install -r requirements-api.txt
python -m pip install langgraph langchain-core langchain-openai langchain-text-splitters
python -m pip install 'pymilvus[model]' pymongo minio torch FlagEmbedding
python -m pip install python-dotenv openai-agents dashscope requests colorlog tomlkit
```

### 5.3 配置环境变量

在项目根目录创建 `.env` 文件，以下为配置示例。模型名称、数据库连接凭据、服务地址和 API 密钥需填写实际可用的配置。

```dotenv
# MongoDB 与 LangGraph 检查点存储
MONGO_URL=mongodb://127.0.0.1:27017
MONGO_DB_NAME=kb001

# Milvus
MILVUS_URL=http://127.0.0.1:19530
CHUNKS_COLLECTION=chunks
ITEM_NAME_COLLECTION=item_names
EMBEDDING_DIM=1024

# BGE-M3 本地向量模型
BGE_M3_PATH=BAAI/bge-m3
BGE_DEVICE=cpu
BGE_FP16=false

# 大模型及视觉模型
OPENAI_API_BASE=https://your-llm-endpoint.example/v1
OPENAI_API_KEY=your-api-key
LLM_DEFAULT_MODEL=your-chat-model
LLM_DEFAULT_TEMPERATURE=0.2
VL_MODEL=your-vision-model
ITEM_MODEL=your-item-model

# 百炼 MCP 与 DashScope 精排
MCP_DASHSCOPE_BASE_URL=https://your-mcp-endpoint.example
TEXT_RERANK_MODEL=your-rerank-model
TEXT_RERANK_INSTRUCT=根据查询评估文档相关性

# MinerU PDF 解析
MINERU_BASE_URL=https://your-mineru-endpoint.example
MINERU_API_TOKEN=your-mineru-token

# MinIO 图片对象存储
MINIO_ENDPOINT=127.0.0.1:9000
MINIO_ACCESS_KEY=your-minio-access-key
MINIO_SECRET_KEY=your-minio-secret-key
MINIO_BUCKET_NAME=knowledge-base
MINIO_IMG_DIR=images

# FastAPI 可选配置
API_CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
KB_MAX_UPLOAD_BYTES=209715200
```

配置说明：

- `BGE_M3_PATH` 为模型名称或已下载模型的本地路径，`BGE_DEVICE` 应根据实际模型运行设备配置，CPU 模式使用 `BGE_FP16=false`。
- `OPENAI_API_KEY` 在现有代码中同时用于 LLM、百炼 MCP 和 DashScope 精排服务，需确保对应服务可用。文档导入时的商品识别使用 `LLM_DEFAULT_MODEL`，查询时的商品名称提取使用 `ITEM_MODEL`，图片描述使用 `VL_MODEL`。
- `MONGO_URL` 需要包含数据库所要求的认证信息（例如用户名、密码和 `authSource`）。查询图复用历史会话的 MongoDB 连接和数据库名称。
- `MINIO_ENDPOINT` 使用 `主机:端口` 格式，`MINIO_IMG_DIR` 为图片对象目录前缀。
- `MINERU_BASE_URL` 应填写服务的 API 基础地址，导入节点会追加 `/file-urls/batch` 与 `/extract-results/batch/` 路径。`MCP_DASHSCOPE_BASE_URL` 应填写可访问的 Streamable HTTP MCP 端点。
- `API_CORS_ORIGINS` 为允许访问接口的前端来源，多个地址以逗号分隔。`KB_MAX_UPLOAD_BYTES` 控制单文件上传上限，默认 200 MiB。
- 各配置模块通过 `load_dotenv()` 加载环境变量，终端已存在的同名变量优先于 `.env`。若实际连接地址与 `.env` 不一致，应先检查终端环境变量。

## 6. 前后端启动命令

确认外部服务已启动且 `.env` 已正确配置后，使用两个独立终端分别启动后端与前端。

### 6.1 启动后端（终端一）

在项目根目录执行：

```bash
conda activate knowledge_base
python main.py
```

开发时也可以通过 Uvicorn 启动并自动重载代码：

```bash
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

- 后端服务地址：[http://127.0.0.1:8000](http://127.0.0.1:8000)
- Swagger 接口文档：[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- OpenAPI 规范：[http://127.0.0.1:8000/openapi.json](http://127.0.0.1:8000/openapi.json)

服务启动时初始化并编译知识库查询图、导入图，创建 MongoDB 检查点集合。可通过 Swagger 查看接口参数并进行调试。

### 6.2 启动前端（终端二）

在项目根目录执行：

```bash
cd frontend
npm ci
npm run dev
```

首次安装依赖后，日常开发只需在 `frontend` 目录中执行 `npm run dev`。

浏览器打开 [http://127.0.0.1:5173](http://127.0.0.1:5173)，即可进入掌柜智库工作台。Vite 将 `/api` 请求代理至 `http://127.0.0.1:8000`，默认无需修改前端接口地址。

后端使用其他端口时，可在启动前端前设置代理目标，例如：

```bash
KB_API_TARGET=http://127.0.0.1:8001 npm run dev
```

### 6.3 前端生产构建及预览

```bash
cd frontend
npm run build
npm run preview
```

`npm run build` 先进行 TypeScript 类型检查，再生成 `frontend/dist` 静态文件。预览服务默认端口为 4173，并保留 `/api` 代理配置。正式部署时可通过同源服务器代理 `/api`；如果前后端使用不同域名，可在构建之前设置 `VITE_API_BASE_URL`，同时将前端来源加入后端 `API_CORS_ORIGINS`。

## 7. 后端接口

完整请求、响应模型及参数说明见 [Swagger UI](http://127.0.0.1:8000/docs)。

### 7.1 普通问答

`POST /api/chat`

```bash
curl -X POST http://127.0.0.1:8000/api/chat \
  -H 'Content-Type: application/json' \
  -d '{"session_id":"demo-session","query":"华为 P60 的电池容量是多少？"}'
```

返回 JSON，包括查询任务标识、答案、引用来源及商品候选信息。其中 `status` 为 `completed` 或 `waiting_confirmation`，`answer_type` 为 `answer`、`clarification`、`not_found` 或 `no_context`。

### 7.2 SSE 流式问答

`POST /api/chat/stream`

```bash
curl -N -X POST http://127.0.0.1:8000/api/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"session_id":"demo-session","query":"华为 P60 的主要参数有哪些？"}'
```

SSE 使用 `text/event-stream`，每个事件包含 `event` 名称和 JSON 格式的 `data`：

- `status`：当前查询进度，包含 `thread_id`。
- `delta`：答案文本增量，前端按收到顺序拼接 `content` 字段。
- `references`：引用资料列表。
- `clarification`：当前查询已暂停，返回 `thread_id`、`candidate_items`、`candidate_groups` 等字段。
- `done`：查询完成，返回完整 `ChatResponse`。
- `error`：执行失败，返回 `status_code` 和错误详情。

`clarification`、`done`、`error` 为终止事件。直接返回的商品确认或无资料提示可能没有 `delta`，前端应使用终止事件中的完整 `answer`。

### 7.3 商品确认及恢复

`POST /api/chat/confirm`

将响应中的 `thread_id` 和实际候选商品填入请求：

```json
{
  "session_id": "demo-session",
  "thread_id": "替换为待确认任务的实际 thread_id",
  "selections": "华为 P60 Pro",
  "stream": true
}
```

`selections` 支持单个候选商品名称，也支持多个候选组的映射对象，例如 `{"华为手机":"华为 P60 Pro","华为手表":"华为 WATCH 4"}`。键和值均需与实际候选组匹配。`stream: true` 开启流式恢复，省略或设为 `false` 返回普通 JSON。

无效选择返回 400，任务不存在或会话不匹配返回 404，已完成任务或正在执行的任务返回 409。在 SSE 已开始传输的情况下，业务错误通过 `error` 事件返回对应状态码。

### 7.4 获取会话历史

`GET /api/chat/history/{session_id}`

```bash
curl 'http://127.0.0.1:8000/api/chat/history/demo-session?limit=50&offset=0'
```

`limit` 默认为 50，范围 1–100。`offset` 为从最新消息开始跳过的条数，返回的消息按时间正序排列，`has_more` 表示是否还有更早的消息。

### 7.5 导入知识库文档

`POST /api/knowledge/import`

```bash
curl -X POST http://127.0.0.1:8000/api/knowledge/import \
  -F 'file=@说明书.pdf'
```

上传请求采用 `multipart/form-data`，文件表单字段为 `file`。支持 PDF 和 UTF-8 Markdown，默认文件大小上限 200 MiB。成功时返回 `task_id`、`file_name`、`file_title`、`item_name` 和 `chunk_count` 等信息。

## 8. 使用流程

1. 启动 MongoDB、Milvus、MinIO 等依赖服务并完成 `.env` 配置。
2. 分别启动 FastAPI 后端和 Vite 前端。
3. 打开工作台，通过左侧「导入文档」上传商品说明书或产品手册，等待导入成功。
4. 新建对话并输入商品问题，查看实时检索进度与回答。
5. 若返回多个候选型号，选择准确的商品并点击「确认并继续」，系统将恢复当前查询。
6. 回答结束后展开「参考资料」，查看本地文档片段信息或网络来源。
7. 可切换历史对话或刷新页面，查看已保存的消息及待确认任务。

## 9. 常见联调问题

- **前端提示后端未连接**：确认 FastAPI 已启动、端口为 8000，访问 `/docs` 检查接口是否可用；若使用自定义端口，需要同步修改 `KB_API_TARGET`。
- **MongoDB 连接失败**：检查连接地址、端口、认证信息和 `MONGO_DB_NAME`，并确认终端环境变量没有意外覆盖配置。
- **无法匹配商品或缺少资料**：先导入包含目标商品的文档，确认商品名称集合和文档片段集合均已成功写入，且导入与查询使用同样的 BGE-M3 模型及向量集合配置。
- **首次查询耗时较长**：BGE-M3 的首次加载或模型下载需要一定时间，PDF 解析、联网搜索、大模型生成等外部服务也会影响处理时延。
- **文档导入失败**：核对文件格式、编码、文件大小以及 MinerU、Milvus、MinIO 和模型服务配置，根据接口错误及后端日志定位失败节点。
