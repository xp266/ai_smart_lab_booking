# 实验室智能预约系统

基于 Agent 的实验室智能预约系统，前后端分离架构。

覆盖完整的实验室预约业务（实验室、设备、预约、审核、取消），并接入基于 LangGraph 的智能预约 Agent：支持 RAG 知识库检索、工具调用查库、确认后提交预约、SSE 流式输出与过程可见。

## 技术栈

**后端**

| 技术 | 说明 |
| --- | --- |
| FastAPI | Web 框架，自动生成 OpenAPI 文档 |
| SQLAlchemy 2.x (async) | ORM，配合 aiomysql 驱动 |
| MySQL | 数据库 |
| Alembic | 数据库版本迁移 |
| Pydantic Settings | 配置管理，从 `.env` 读取 |
| PyJWT / bcrypt | JWT 签发鉴权、密码哈希 |
| LangGraph | Agent 状态图编排（StateGraph + ToolNode） |
| LangChain / langchain-openai | 工具定义（@tool）与 ChatOpenAI 异步调用 |
| OpenAI SDK | 兼容 OpenAI 接口的大模型调用 |
| Chroma | 本地向量数据库，持久化实验室知识库索引 |
| sentence-transformers | 中文向量模型 `bge-small-zh-v1.5`，用于知识库语义检索 |

**前端**

| 技术 | 说明 |
| --- | --- |
| Vue 3 | 组合式 API + `<script setup>` |
| TypeScript | 全量类型标注 |
| Vite | 构建与开发服务器 |
| Pinia | 状态管理 |
| Vue Router | 路由、登录守卫与管理员守卫 |
| Element Plus | UI 组件库 |
| Axios | 普通接口请求，统一拦截器 |
| marked / DOMPurify | AI 回复 markdown 渲染与 XSS 过滤 |

## 功能进度

| 模块 | 状态 | 说明 |
| --- | --- | --- |
| 注册 / 登录 | ✅ | 邮箱必填且唯一，支持用户名或邮箱登录 |
| JWT 鉴权 | ✅ | 自动携带 Bearer token，401 统一跳登录页 |
| 个人信息 | ✅ | 查看与修改资料，头像上传 |
| 修改密码 | ✅ | 校验旧密码，修改后强制重新登录 |
| 用户管理 | ✅ | 仅管理员，分页、按姓名/用户名搜索、新增、编辑、删除 |
| 实验室管理 | ✅ | 仅管理员，分页、按名称/位置搜索、新增、编辑、删除、封面上传 |
| 设备管理 | ✅ | 仅管理员，分页、按实验室筛选、新增、编辑、删除、图片上传 |
| 学生端实验室列表 | ✅ | 仅展示开放中的实验室，卡片布局、名称搜索 |
| 学生端设备列表 | ✅ | 按实验室查看设备，维修中设备不可预约 |
| 提交预约 | ✅ | 可只预约实验室或预约设备，校验开放时间、设备状态与时段冲突 |
| 我的预约 | ✅ | 分页、按状态筛选、本人待审核预约可取消 |
| 预约审核 | ✅ | 仅管理员，默认筛选待审核，可通过或拒绝 |
| 过期待审核自动取消 | ✅ | 后台任务启动时立即扫描，之后每 60 秒扫描一次 |
| 实验室知识库 RAG | ✅ | markdown 知识文档，Chroma 持久化向量检索，Agent 通过 `search_lab_docs` 按需查阅 |
| AI 智能助手 | ✅ | LangGraph Agent，工具调用查知识库/实验室/设备、确认后提交预约 |
| 流式输出 | ✅ | SSE 推送状态、工具开始/结束过程与逐字 token |
| AI 会话持久化 | ✅ | 多会话管理，历史栏默认收起可展开，刷新可回放历史；只取最近 20 条成功消息作为上下文；失败/中断消息落库保留 |
| AI 用量流水 | ✅ | 每轮一条汇总 + 每次模型调用一条明细；采集 token、推理/模型缓存、工具耗时、首字/总耗时、预估费用 |
| AI 用量看板 | ✅ | 仅管理员：统计卡片、多条件筛选、流水列表与详情抽屉（问答快照、模型/工具明细） |
| 系统首页 | ✅ | 欢迎区、统计卡片、能力说明、按角色展示快捷入口 |

## 接口一览

普通接口统一响应信封：`{ "code": 200, "message": "...", "data": ... }`，失败时 `code` 与 HTTP 状态码一致。
AI 流式接口返回 `text/event-stream`，每帧格式为 `data: {json}\n\n`。

**认证**

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/auth/register` | 公开 | 注册并返回 token |
| POST | `/api/auth/login` | 公开 | 登录并返回 token |

**当前用户**

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/api/user/me` | 登录 | 获取当前用户信息 |
| PUT | `/api/user/me` | 登录 | 修改当前用户资料（不能改角色与状态） |
| PUT | `/api/user/password` | 登录 | 修改密码 |

**用户管理（仅管理员）**

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/user/list?page=1&page_size=10&key_words=` | 分页查询，按姓名或用户名模糊搜索 |
| POST | `/api/user` | 新增用户 |
| PUT | `/api/user/{user_id}` | 修改用户 |
| DELETE | `/api/user/{user_id}` | 删除用户（不能删当前登录账号） |

**实验室**

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/api/lab/list?page=1&page_size=10&key_words=&status=` | 登录 | 分页查询，按名称或位置搜索，可按状态筛选 |
| GET | `/api/lab/{lab_id}` | 登录 | 查询实验室详情 |
| POST | `/api/lab` | 管理员 | 新增实验室（名称不可重复） |
| PUT | `/api/lab/{lab_id}` | 管理员 | 修改实验室 |
| DELETE | `/api/lab/{lab_id}` | 管理员 | 删除实验室 |

**设备**

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| GET | `/api/equipment/list?page=1&page_size=10&key_words=&lab_id=` | 登录 | 分页查询，可按实验室和设备名称筛选 |
| POST | `/api/equipment` | 管理员 | 新增设备（同一实验室下名称不可重复） |
| PUT | `/api/equipment/{equipment_id}` | 管理员 | 修改设备 |
| DELETE | `/api/equipment/{equipment_id}` | 管理员 | 删除设备 |

**预约**

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/reservation` | 登录 | 提交预约，`equipment_id` 为空表示只预约实验室 |
| GET | `/api/reservation/list?page=1&page_size=10&status=` | 登录 | 分页查询，学生只看自己，管理员看全部 |
| PUT | `/api/reservation/{reservation_id}/cancel` | 登录 | 取消预约，仅本人待审核的预约可取消 |
| PUT | `/api/reservation/{reservation_id}/audit` | 管理员 | 审核预约，`status` 为 1 通过或 2 拒绝 |

**AI 助手**

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/ai/chat/stream` | 登录 | SSE 流式对话，请求体 `{ conversation_id?, content }`，事件类型：`meta` / `status` / `tool_start` / `tool_end` / `token` / `done` / `error` |
| GET | `/api/ai/conversations?page=1&page_size=50` | 登录 | 当前用户的会话列表，按最后消息时间倒序 |
| GET | `/api/ai/conversations/{conversation_id}/messages` | 登录 | 某个会话的全部消息（含工具调用摘要），仅本人 |
| DELETE | `/api/ai/conversations/{conversation_id}` | 登录 | 删除会话及消息，用量流水保留 |

**AI 用量流水（仅管理员）**

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/ai/usage/list?page=1&page_size=10` | 分页查询，支持 `start_date` / `end_date` / `user_key_words` / `status` / `cache_hit` / `model` |
| GET | `/api/ai/usage/stats` | 聚合统计：请求数、token、模型缓存命中率、预估费用 |
| GET | `/api/ai/usage/models` | 流水里出现过的模型名称，用于筛选项 |
| GET | `/api/ai/usage/{log_id}` | 单条详情：问答快照、工具调用明细、每次模型调用明细 |

**文件**

| 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/files/upload` | 登录 | 上传文件，返回 `/uploads/xxx` 访问地址 |

**其他**

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/health` | 健康检查 |

## 文件结构

```
ai_smart_lab_booking/
├── backend/                          # FastAPI 后端
│   ├── alembic/                      # 数据库迁移
│   │   ├── versions/                 # 各版本迁移脚本
│   │   ├── env.py                    # 迁移环境配置，从 .env 注入连接串
│   │   └── script.py.mako            # 迁移文件模板
│   ├── app/
│   │   ├── api/                      # 路由层：只做参数接收与响应封装
│   │   │   ├── ai.py                 # AI 流式对话（SSE）与会话管理
│   │   │   ├── ai_usage.py           # AI 用量流水查询（仅管理员）
│   │   │   ├── auth.py               # 登录 / 注册
│   │   │   ├── equipment.py          # 设备管理
│   │   │   ├── files.py              # 文件上传
│   │   │   ├── health.py             # 健康检查
│   │   │   ├── lab.py                # 实验室管理
│   │   │   ├── reservation.py        # 预约提交、列表、取消、审核
│   │   │   └── user.py               # 当前用户、用户管理
│   │   ├── common/
│   │   │   ├── exceptions.py         # 业务异常与全局异常处理器
│   │   │   └── response.py           # 统一响应信封与分页结构
│   │   ├── dependencies/
│   │   │   └── auth.py               # JWT 鉴权依赖、管理员校验
│   │   ├── models/                   # ORM 模型
│   │   │   ├── ai.py                 # AI 会话、消息、用量流水、模型调用明细
│   │   │   ├── base.py               # 基类：id / create_time / update_time
│   │   │   ├── equipment.py          # 设备表
│   │   │   ├── lab.py                # 实验室表
│   │   │   ├── reservation.py        # 预约表
│   │   │   └── user.py               # 用户表
│   │   ├── schemas/                  # 请求与响应模型
│   │   │   ├── ai.py                 # 对话请求、会话、消息、用量流水与统计响应
│   │   │   ├── auth.py               # 登录、注册请求与登录响应
│   │   │   ├── equipment.py          # 设备请求与响应
│   │   │   ├── file.py               # 上传文件响应
│   │   │   ├── lab.py                # 实验室请求与响应
│   │   │   ├── reservation.py        # 预约请求、响应与审核请求
│   │   │   └── user.py               # 用户请求与响应
│   │   ├── services/                 # 业务逻辑层
│   │   │   ├── agent_service.py      # LangGraph Agent 构建、SSE 事件流与用量采集
│   │   │   ├── agent_tools.py        # Agent 工具（异步，复用业务 service 与知识库）
│   │   │   ├── ai_chat_service.py    # 会话与消息持久化、历史上下文加载
│   │   │   ├── ai_usage_service.py   # 用量采集器、流水落库、列表/详情/统计
│   │   │   ├── auth_service.py       # 认证与注册的落库逻辑
│   │   │   ├── equipment_service.py  # 设备业务逻辑
│   │   │   ├── file_service.py       # 文件保存逻辑
│   │   │   ├── kb_service.py         # RAG 知识库：加载模型、向量索引自动重建、语义检索
│   │   │   ├── lab_service.py        # 实验室业务逻辑
│   │   │   ├── reservation_service.py # 预约业务逻辑与过期扫描任务
│   │   │   └── user_service.py       # 用户业务逻辑
│   │   ├── utils/
│   │   │   ├── datetime_utils.py     # UTC 与本地时间、日期筛选范围转换
│   │   │   ├── jwt.py                # token 签发与解析
│   │   │   └── password.py           # 密码哈希与校验
│   │   ├── config.py                 # 配置项与校验，启动即校验密钥强度
│   │   ├── database.py               # 异步引擎、会话工厂、get_db 依赖
│   │   └── main.py                   # 应用入口，注册路由、CORS、异常处理器
│   ├── data/
│   │   ├── chroma/                   # Chroma 向量索引持久化目录（自动生成，已 gitignore）
│   │   └── kb/                       # 实验室知识库 markdown 文档
│   ├── models/                       # 本地向量模型目录（可选，已 gitignore）
│   ├── alembic.ini                   # Alembic 主配置
│   ├── pyproject.toml                # Ruff 格式化与检查配置
│   ├── requirements.txt              # 后端依赖
│   ├── .env                          # 本地环境变量（已 gitignore）
│   └── .env.example                  # 环境变量模板
├── frontend/                         # Vue 3 前端
│   ├── public/                       # 静态资源，如 logo.png
│   ├── src/
│   │   ├── api/
│   │   │   ├── request.ts            # axios 实例、token 注入、响应拆信封
│   │   │   ├── ai.ts                 # AI 流式对话（fetch + ReadableStream）与会话接口
│   │   │   ├── aiUsage.ts            # AI 用量流水与统计接口
│   │   │   ├── auth.ts               # 登录 / 注册接口
│   │   │   ├── equipment.ts          # 设备接口
│   │   │   ├── file.ts               # 文件上传接口
│   │   │   ├── lab.ts                # 实验室接口
│   │   │   ├── reservation.ts        # 预约接口
│   │   │   ├── user.ts               # 用户与个人信息接口
│   │   │   └── types.ts              # 与后端 schemas 对应的类型定义
│   │   ├── assets/                   # 全局与登录页样式
│   │   ├── components/
│   │   │   └── ReserveDialog.vue     # 预约弹窗（实验室、设备共用）
│   │   ├── layouts/
│   │   │   └── Layout.vue            # 顶栏 + 侧边菜单的主布局
│   │   ├── router/
│   │   │   └── index.ts              # 路由表、登录守卫、管理员守卫
│   │   ├── stores/
│   │   │   └── user.ts               # 登录态与用户信息，localStorage 持久化
│   │   ├── utils/
│   │   │   └── markdown.ts           # markdown 渲染 + DOMPurify 清理
│   │   ├── views/
│   │   │   ├── Login.vue             # 登录页
│   │   │   ├── Register.vue          # 注册页
│   │   │   ├── Profile.vue           # 个人信息
│   │   │   ├── Password.vue          # 修改密码
│   │   │   ├── Home.vue              # 系统首页
│   │   │   ├── User.vue              # 用户管理（管理员）
│   │   │   ├── Lab.vue               # 实验室管理（管理员）
│   │   │   ├── Device.vue            # 设备管理（管理员）
│   │   │   ├── LabList.vue           # 实验室列表（学生）
│   │   │   ├── LabEquipment.vue      # 实验室设备列表（学生）
│   │   │   ├── MyReservation.vue     # 我的预约
│   │   │   ├── AuditReservation.vue  # 预约审核（管理员）
│   │   │   ├── AIChat.vue            # AI 智能助手（多会话 + 流式对话）
│   │   │   └── AiUsage.vue           # AI 用量流水看板（管理员）
│   │   ├── App.vue
│   │   └── main.ts                   # 应用入口，挂载 Pinia / Router / Element Plus
│   ├── env.d.ts                      # 环境类型与 RouteMeta 扩展
│   ├── index.html                    # 页面模板
│   ├── vite.config.ts                # 别名 @、/api 与 /uploads 反向代理
│   ├── package.json                  # 前端依赖与脚本
│   └── tsconfig*.json                # TypeScript 配置
└── .gitignore
```

## 快速启动

### 1. 后端

需要 Python 3.10+ 与可用的 MySQL 实例。

```bash
cd backend

# 创建并激活虚拟环境
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 安装依赖
pip install -r requirements.txt

# 准备配置：复制模板后按需修改
copy .env.example .env          # Windows
# cp .env.example .env          # macOS / Linux
```

```bash
# 执行数据库迁移，创建表结构
alembic upgrade head

# 启动开发服务器（热重载）
uvicorn app.main:app --reload --port 7999
```

首次启动会自动下载中文向量模型 `BAAI/bge-small-zh-v1.5`（约 90MB），并把 `backend/data/kb/` 下的 markdown 文档导入 `backend/data/chroma/`。网络不便时可手动把模型放到 `backend/models/bge-small-zh-v1.5`，并在 `.env` 中设置 `KB_MODEL_PATH=./models/bge-small-zh-v1.5`。

### 2. 前端

需要 Node.js `^22.18.0 || >=24.12.0`。

```bash
cd frontend
npm install
npm run dev
```

### 3. 访问地址

| 服务 | 地址 |
| --- | --- |
| 前端页面 | http://localhost:5173 |
| 后端服务 | http://127.0.0.1:7999 |
| 接口文档 | http://127.0.0.1:7999/docs |

## 环境变量

`backend/.env` 中需要配置：

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `APP_NAME` | ✅ | 应用名称 |
| `DEBUG` | ✅ | 是否开启调试，开启后打印 SQL |
| `DATABASE_URL` | ✅ | `mysql+aiomysql://用户:密码@地址:3306/库名?charset=utf8mb4` |
| `JWT_SECRET_KEY` | ✅ | 至少 32 位随机字符串，启动时校验 |
| `LLM_BASE_URL` | ✅ | 大模型接口地址，兼容 OpenAI 格式，如 `https://api.agnes-ai.cn/v1` |
| `LLM_MODEL` | ✅ | 模型名称，需支持 Tool Calling |
| `LLM_API_KEY` | ✅ | 大模型 API Key，只放在 `.env`，不要提交到仓库 |
| `CORS_ORIGINS` | | 允许跨域的前端地址，逗号分隔 |
| `JWT_EXPIRE_HOURS` | | token 有效期，默认 24 小时 |
| `JWT_ALGORITHM` | | JWT 加密算法，默认 `HS256` |
| `MAX_FILE_SIZE` | | 上传文件大小上限（字节），默认 100MB |
| `UPLOAD_DIR` | | 上传目录，默认 `backend/uploads` |
| `ALLOWED_EXTENSIONS` | | 允许的后缀，逗号分隔 |
| `KB_MODEL_PATH` | | 知识库向量模型，本地模型目录或 HuggingFace 模型名，默认 `BAAI/bge-small-zh-v1.5` |
| `LLM_INPUT_PRICE` | | 输入 token 单价（元 / 百万 token），默认 0 表示不计费用 |
| `LLM_OUTPUT_PRICE` | | 输出 token 单价（元 / 百万 token），默认 0 表示不计费用 |
| `LLM_CACHED_INPUT_PRICE` | | 缓存命中输入 token 单价，不填时与 `LLM_INPUT_PRICE` 相同 |

## 常用命令

**后端**

```bash
uvicorn app.main:app --reload --port 7999  # 启动开发服务器
alembic revision --autogenerate -m "描述"   # 根据模型变更生成迁移
alembic upgrade head                       # 迁移到最新版本
alembic downgrade -1                       # 回退一个版本
alembic current                            # 查看当前数据库版本
alembic check                              # 检查模型与数据库是否一致
ruff check app                             # 代码检查
ruff format app                            # 代码格式化
```

**前端**

```bash
npm run dev         # 启动开发服务器
npm run type-check  # 类型检查
npm run build       # 类型检查 + 生产构建
npm run preview     # 预览构建产物
npm run lint        # oxlint + eslint 自动修复
npm run format      # prettier 格式化 src/
```

## AI 助手说明

- 对话走 `POST /api/ai/chat/stream`（SSE），前端使用 `fetch` + `ReadableStream` 读取事件并逐字展示。
- Agent 基于 LangGraph `StateGraph`：`agent` 节点调用模型，`tools` 节点执行工具，`tools_condition` 决定继续调工具还是结束。
- 工具在 `agent_tools.py` 中定义，全部复用已有业务 service（异步），包括：检索实验室知识库（`search_lab_docs`）、查询开放实验室、查询实验室设备、创建预约、获取当前日期。
- RAG 知识库文档放在 `backend/data/kb/`（预约规则、审核取消、开放时间、安全规范、设备使用、违规处理、常见问题、各实验室简介等），整篇导入 Chroma 向量库；检索时先取 5 篇候选，按相关度 `1 / (1 + 距离) >= 0.62` 过滤后最多取 2 篇交给模型。
- 索引按文档内容 hash 持久化在 `backend/data/chroma/`：新增、修改或删除 `data/kb/` 下的 markdown 文件后重启后端会自动全量重建，无需手动删除索引目录。
- 服务启动时在 lifespan 中通过 `asyncio.to_thread` 预热向量模型并预热检索，工具调用也在线程中执行，避免阻塞事件循环拖慢 SSE 首字。
- 系统提示词要求知识类问题优先调用 `search_lab_docs` 并依据资料回答，不编造资料外内容；当前开放实验室与实时信息走 `list_open_labs`；提交预约前必须先复述实验室/设备、日期、时段并等待用户确认。

### 会话持久化

- 对话按会话保存在 `ai_conversations` 与 `ai_messages` 表，`POST /api/ai/chat/stream` 首次不传 `conversation_id` 会新建会话并返回 `meta` 事件（会话 ID、标题、请求 ID），前端据此刷新侧栏。
- 每次请求以数据库中的历史为准：读取该会话最近 20 条成功消息（10 轮）作为上下文，前端不再上传历史；失败或中断的助手消息保留展示但不进入后续上下文。
- 成功/失败/用户中断（断开连接）都会把助手消息与用量流水落库；正常结束时先落库再发 `done` 事件，中断时用 `asyncio.shield` 保证落库完成。
- 删除会话会级联删除消息，但用量流水保存账号、姓名、会话标题快照且不设外键，审计记录不受影响。

### 用量流水

- 一轮对话对应一条 `ai_usage_logs`（汇总），每次模型调用对应一条 `ai_llm_calls`（明细：第几步、模型、输入/输出/推理/缓存 token、耗时、`finish_reason`）；工具调用以 JSON 存在流水里，包含参数、结果预览、耗时和命中的知识库文档。
- 用量通过 LangGraph `astream_events` 采集：`on_chat_model_end` 读取 `usage_metadata`（`ChatOpenAI` 开启 `stream_usage=True`），`on_tool_start` / `on_tool_end` 记录工具耗时，首个 `token` 记录首字耗时。
- 缓存指标为模型侧 `cached_tokens / input_tokens`，即服务商返回的上下文缓存命中。
- 预估费用按 `.env` 中每百万 token 单价计算；未配置时显示 `-`，不硬编码价格。
- 管理员在「AI 用量流水」页面（`/manager/ai-usage`）查看统计卡片、按日期/用户/状态/模型缓存筛选流水，点击详情查看问答快照、每次模型调用与工具调用明细。
