# 实验室智能预约系统

基于 Agent 的实验室智能预约系统，前后端分离架构。

当前已完成**用户认证闭环**：注册、登录、JWT 鉴权、登录态持久化与顶栏用户信息展示。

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

**前端**

| 技术 | 说明 |
| --- | --- |
| Vue 3 | 组合式 API + `<script setup>` |
| TypeScript | 全量类型标注 |
| Vite | 构建与开发服务器 |
| Pinia | 状态管理 |
| Vue Router | 路由与登录守卫 |
| Element Plus | UI 组件库 |
| Axios | HTTP 请求，统一拦截器 |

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
│   │   │   ├── auth.py               # 登录 / 注册
│   │   │   └── user.py               # 当前用户信息
│   │   ├── common/
│   │   │   ├── exceptions.py         # 业务异常与全局异常处理器
│   │   │   └── response.py           # 统一响应信封
│   │   ├── dependencies/
│   │   │   └── auth.py               # JWT 鉴权依赖，解析并校验当前用户
│   │   ├── models/                   # ORM 模型
│   │   │   ├── base.py               # 基类：id / create_time / update_time
│   │   │   └── user.py               # 用户表
│   │   ├── schemas/                  # 请求与响应模型
│   │   │   ├── auth.py               # 登录、注册请求与登录响应
│   │   │   └── user.py               # 用户响应
│   │   ├── services/                 # 业务逻辑层
│   │   │   └── auth_service.py       # 认证与注册的落库逻辑
│   │   ├── utils/
│   │   │   ├── jwt.py                # token 签发与解析
│   │   │   └── password.py           # 密码哈希与校验
│   │   ├── config.py                 # 配置项与校验，启动即校验密钥强度
│   │   ├── database.py               # 异步引擎、会话工厂、get_db 依赖
│   │   └── main.py                   # 应用入口，注册路由、CORS、异常处理器
│   ├── alembic.ini                   # Alembic 主配置
│   ├── requirements.txt              # 后端依赖
│   ├── .env                          # 本地环境变量（已 gitignore）
│   └── .env.example                  # 环境变量模板
├── frontend/                         # Vue 3 前端
│   ├── public/                       # 静态资源，如 logo.png
│   ├── src/
│   │   ├── api/
│   │   │   ├── request.ts            # axios 实例、token 注入、响应拆信封
│   │   │   ├── auth.ts               # 登录 / 注册 / 用户信息接口
│   │   │   └── types.ts              # 与后端 schemas 对应的类型定义
│   │   ├── assets/                   # 全局与登录页样式
│   │   ├── layouts/
│   │   │   └── Layout.vue            # 顶栏 + 侧边菜单的主布局
│   │   ├── router/
│   │   │   └── index.ts              # 路由表、登录守卫、401 跳转
│   │   ├── stores/
│   │   │   └── user.ts               # 登录态与用户信息，localStorage 持久化
│   │   ├── views/
│   │   │   ├── Login.vue             # 登录页
│   │   │   ├── Register.vue          # 注册页
│   │   │   ├── Home.vue              # 系统首页（待开发）
│   │   │   ├── Lab.vue               # 实验室管理（待开发）
│   │   │   ├── Device.vue            # 设备管理（待开发）
│   │   │   └── User.vue              # 用户管理（待开发）
│   │   ├── App.vue
│   │   └── main.ts                   # 应用入口，挂载 Pinia / Router / Element Plus
│   ├── index.html                    # 页面模板
│   ├── vite.config.ts                # 别名 @、/api 反向代理到后端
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

## 常用命令

**后端**

```bash
uvicorn app.main:app --reload --port 7999  # 启动开发服务器
alembic revision --autogenerate -m "描述"   # 根据模型变更生成迁移
alembic upgrade head                       # 迁移到最新版本
alembic downgrade -1                       # 回退一个版本
```

**前端**

```bash
npm run dev         # 启动开发服务器
npm run build       # 类型检查 + 生产构建
npm run preview     # 预览构建产物
npm run lint        # oxlint + eslint 自动修复
npm run format      # prettier 格式化 src/
```
