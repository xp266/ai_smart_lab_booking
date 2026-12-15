# 实验室智能预约系统

基于 Agent 的实验室智能预约系统，前后端分离架构。

当前已完成**认证、用户管理与实验室管理**：注册、登录、JWT 鉴权、登录态持久化、个人信息与头像上传、修改密码、用户分页查询与增删改（管理员）、实验室分页查询与增删改（管理员）。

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
| Vue Router | 路由、登录守卫与管理员守卫 |
| Element Plus | UI 组件库 |
| Axios | HTTP 请求，统一拦截器 |

## 功能进度

| 模块 | 状态 | 说明 |
| --- | --- | --- |
| 注册 / 登录 | ✅ | 邮箱必填且唯一，支持用户名或邮箱登录 |
| JWT 鉴权 | ✅ | 自动携带 Bearer token，401 统一跳登录页 |
| 个人信息 | ✅ | 查看与修改资料，头像上传 |
| 修改密码 | ✅ | 校验旧密码，修改后强制重新登录 |
| 用户管理 | ✅ | 仅管理员，分页、按姓名/用户名搜索、新增、编辑、删除 |
| 实验室管理 | ✅ | 仅管理员，分页、按名称/位置搜索、新增、编辑、删除、封面上传 |
| 系统首页 | 🚧 | 占位页面，待开发 |
| 设备管理 | 🚧 | 占位页面，待开发 |

## 接口一览

统一响应信封：`{ "code": 200, "message": "...", "data": ... }`，失败时 `code` 与 HTTP 状态码一致。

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

**实验室管理（仅管理员）**

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/lab/list?page=1&page_size=10&key_words=` | 分页查询，按名称或位置模糊搜索 |
| POST | `/api/lab` | 新增实验室（名称不可重复） |
| PUT | `/api/lab/{lab_id}` | 修改实验室 |
| DELETE | `/api/lab/{lab_id}` | 删除实验室 |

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
│   │   │   ├── auth.py               # 登录 / 注册
│   │   │   ├── files.py              # 文件上传
│   │   │   ├── lab.py                # 实验室管理
│   │   │   └── user.py               # 当前用户、用户管理
│   │   ├── common/
│   │   │   ├── exceptions.py         # 业务异常与全局异常处理器
│   │   │   └── response.py           # 统一响应信封与分页结构
│   │   ├── dependencies/
│   │   │   └── auth.py               # JWT 鉴权依赖、管理员校验
│   │   ├── models/                   # ORM 模型
│   │   │   ├── base.py               # 基类：id / create_time / update_time
│   │   │   ├── lab.py                # 实验室表
│   │   │   └── user.py               # 用户表
│   │   ├── schemas/                  # 请求与响应模型
│   │   │   ├── auth.py               # 登录、注册请求与登录响应
│   │   │   ├── file.py               # 上传文件响应
│   │   │   ├── lab.py                # 实验室请求与响应
│   │   │   └── user.py               # 用户请求与响应
│   │   ├── services/                 # 业务逻辑层
│   │   │   ├── auth_service.py       # 认证与注册的落库逻辑
│   │   │   ├── lab_service.py        # 实验室业务逻辑
│   │   │   └── user_service.py       # 用户业务逻辑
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
│   │   │   ├── auth.ts               # 登录 / 注册接口
│   │   │   ├── file.ts               # 文件上传接口
│   │   │   ├── lab.ts                # 实验室接口
│   │   │   ├── user.ts               # 用户与个人信息接口
│   │   │   └── types.ts              # 与后端 schemas 对应的类型定义
│   │   ├── assets/                   # 全局与登录页样式
│   │   ├── layouts/
│   │   │   └── Layout.vue            # 顶栏 + 侧边菜单的主布局
│   │   ├── router/
│   │   │   └── index.ts              # 路由表、登录守卫、管理员守卫
│   │   ├── stores/
│   │   │   └── user.ts               # 登录态与用户信息，localStorage 持久化
│   │   ├── views/
│   │   │   ├── Login.vue             # 登录页
│   │   │   ├── Register.vue          # 注册页
│   │   │   ├── Profile.vue           # 个人信息
│   │   │   ├── Password.vue          # 修改密码
│   │   │   ├── User.vue              # 用户管理（管理员）
│   │   │   ├── Lab.vue               # 实验室管理（管理员）
│   │   │   ├── Home.vue              # 系统首页（待开发）
│   │   │   └── Device.vue            # 设备管理（待开发）
│   │   ├── App.vue
│   │   └── main.ts                   # 应用入口，挂载 Pinia / Router / Element Plus
│   ├── env.d.ts                      # 环境类型与 RouteMeta 扩展
│   ├── index.html                    # 页面模板
│   ├── vite.config.ts                # 别名 @、/api 与 /uploads 反向代理到后端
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
| 接口文档 | http://127.0.0.1:7999/docs |

## 环境变量

`backend/.env` 中需要配置：

| 变量 | 必填 | 说明 |
| --- | --- | --- |
| `APP_NAME` | ✅ | 应用名称 |
| `DEBUG` | ✅ | 是否开启调试，开启后打印 SQL |
| `DATABASE_URL` | ✅ | `mysql+aiomysql://用户:密码@地址:3306/库名?charset=utf8mb4` |
| `JWT_SECRET_KEY` | ✅ | 至少 32 位随机字符串，启动时校验 |
| `CORS_ORIGINS` | | 允许跨域的前端地址，逗号分隔 |
| `JWT_EXPIRE_HOURS` | | token 有效期，默认 24 小时 |
| `MAX_FILE_SIZE` | | 上传文件大小上限（字节），默认 100MB |
| `UPLOAD_DIR` | | 上传目录，默认 `backend/uploads` |
| `ALLOWED_EXTENSIONS` | | 允许的后缀，逗号分隔 |

## 常用命令

**后端**

```bash
uvicorn app.main:app --reload --port 7999  # 启动开发服务器
alembic revision --autogenerate -m "描述"   # 根据模型变更生成迁移
alembic upgrade head                       # 迁移到最新版本
alembic downgrade -1                       # 回退一个版本
alembic current                            # 查看当前数据库版本
alembic check                              # 检查模型与数据库是否一致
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
