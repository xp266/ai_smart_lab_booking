# 实验室智能预约系统

基于 Agent 的实验室智能预约系统，采用前后端分离架构。
覆盖实验室、设备、预约、审核、取消等完整业务流程，并接入基于 LangGraph 的智能预约 Agent，支持 RAG 知识库检索、工具调用、智能预约、SSE 流式输出等能力。

## 技术栈

| 类别   | 技术                                                                  |
| ------ | --------------------------------------------------------------------- |
| 后端   | FastAPI、SQLAlchemy 2.x (async)、MySQL、Alembic、Pydantic、PyJWT、bcrypt |
| Agent  | LangGraph、LangChain、Chroma、sentence-transformers                   |
| 前端   | Vue 3、Vite、TypeScript、Pinia、Vue Router、Element Plus、Axios       |

## 快速启动

### 1. 后端

需要 Python 3.11+ 与可用的 MySQL 实例。

```bash
cd backend

# 创建并激活虚拟环境
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
copy .env.example .env          # Windows
# cp .env.example .env          # macOS / Linux
```

```bash
# 执行数据库迁移，创建表结构
alembic upgrade head

# 启动开发服务器
uvicorn app.main:app --reload --port 18999
```

首次启动会自动下载向量模型 `BAAI/bge-small-zh-v1.5`（约 90MB），并将 `backend/data/kb/` 下的 markdown 文档导入 `backend/data/chroma/`。
可手动配置向量模型，可在 `.env` 中配置 `KB_MODEL_PATH`。

### 2. 前端

需要 Node.js `^22.22.2 || ^24.15.0 || >=26.0.0`。

```bash
cd frontend
npm install
npm run dev
```

生产构建与检查命令：

```bash
npm run build                  # 类型检查并构建到 dist/
npm run lint                   # oxlint + eslint
npm run type-check             # vue-tsc 类型检查
npm test                       # 日期筛选组件回归测试
npm run lint:fix                # 显式执行自动修复；lint 只检查
```

### 3. 访问地址

| 服务     | 地址                       |
| -------- | -------------------------- |
| 前端页面 | http://localhost:18473      |
| 后端服务 | http://127.0.0.1:18999      |
| 接口文档 | http://127.0.0.1:18999/docs |

## Docker 部署

构建并启动：

```bash
docker compose up -d --build
docker compose ps

# 查看日志
docker compose logs -f backend

# 更新镜像并重启
docker compose up -d --build
```

## 其他命令

以下命令在 `backend/` 目录下执行：

```bash
alembic revision --autogenerate -m "描述"   # 根据模型变更生成迁移
alembic downgrade -1                       # 回退一个版本
alembic current                            # 查看当前数据库版本
alembic check                              # 检查模型与数据库是否一致
ruff check app                             # 代码检查
ruff format app                            # 代码格式化
```

> `ruff` 包含在 `requirements-dev.txt` 中，安装开发依赖后即可使用。

预约回归测试使用独立的 SQLite 内存数据库：

```bash
cd backend
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

## 项目结构

```text
ai_smart_lab_booking/
├── backend/                  # FastAPI 后端
│   ├── app/
│   │   ├── api/              # API 接口定义与路由聚合
│   │   ├── services/         # 业务逻辑层
│   │   │   └── agent/        # Agent 对话、工具、知识库、用量与模型价格
│   │   ├── models/           # SQLAlchemy ORM 模型
│   │   ├── schemas/          # Pydantic 请求与响应模型
│   │   ├── common/           # 统一响应、分页与全局异常处理
│   │   ├── dependencies/     # JWT 鉴权、管理员校验依赖等
│   │   ├── utils/            # 时间、JWT、密码工具
│   │   ├── config.py         # 配置加载与启动校验
│   │   ├── database.py       # 异步引擎与会话
│   │   └── main.py           # 应用入口
│   ├── alembic/              # 数据库迁移脚本
│   ├── data/
│   │   ├── kb/               # 知识库 markdown 文档
│   │   └── chroma/           # 向量索引（自动生成，已忽略）
│   ├── models/               # 本地向量模型（可选，已忽略）
│   ├── uploads/              # 上传文件（已忽略）
│   ├── alembic.ini           # Alembic 配置
│   ├── Dockerfile            # 后端生产镜像
│   ├── docker-entrypoint.sh  # 数据库迁移与启动入口
│   ├── pyproject.toml        # Ruff 配置
│   └── requirements.txt      # Python 依赖
├── frontend/                 # Vue 3 前端
│   ├── src/
│   │   ├── api/              # 接口封装与类型定义
│   │   ├── views/            # 页面
│   │   ├── components/       # 通用组件
│   │   ├── layouts/          # 主布局
│   │   ├── router/           # 路由与权限守卫
│   │   ├── stores/           # Pinia 状态
│   │   ├── utils/            # 工具函数
│   │   └── assets/           # 全局样式
│   ├── public/               # 静态资源
│   ├── Dockerfile            # 前端多阶段构建镜像
│   ├── nginx.conf            # 静态资源与接口反向代理
│   ├── vite.config.ts        # 路径别名与接口代理
│   └── package.json
├── docker-compose.yml        # MySQL、后端与前端编排
├── .env.example              # 本地开发与 Compose 共用的环境变量模板
└── README.md
```
