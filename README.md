# 数据库大作业项目说明

本项目当前版本聚焦三件事：
- 文章管理与展示
- 数据源采集入库
- 按用户收藏文章（暂不做学习记录）
- 删除文章并保留删除历史
- 基于最新真实文章做近期情况分析

当前采集 demo 使用 3 个真实 RSS 源，并且每次采集“全源合计只处理 5 条新数据”。已存在的原文链接会被跳过，系统会继续从 RSS 列表中寻找新的文章。

## 页面入口

- `http://127.0.0.1:8000/`：首页
- `http://127.0.0.1:8000/login`：用户登录
- `http://127.0.0.1:8000/pages/articles`：文章列表（可按用户收藏）
- `http://127.0.0.1:8000/pages/analysis`：近期情况分析（读取最新 20 篇真实文章）
- `http://127.0.0.1:8000/pages/sources`：数据源管理（新增 RSS 来源、启用/停用来源）
- `http://127.0.0.1:8000/pages/database-demo`：数据库作业展示页
- `http://127.0.0.1:8000/pages/health`：系统状态
- `http://127.0.0.1:8000/docs`：接口文档

## 页面展示说明

当前页面已经按“作业演示 + 日常使用”重新整理：

| 页面 | 路径 | 主要用途 | 主要关联表 |
| --- | --- | --- | --- |
| 登录页 | `/login` | 独立系统入口，未登录时其他系统页面会自动跳转到这里 | `user_account`、`learner` |
| 首页 | `/` | 轮播展示最新文章、系统统计、常用入口和最近更新 | `article`、`source_config`、`ingest_run_log`、`article_delete_history` |
| 文章列表 | `/pages/articles` | 查看文章、跳转原文、按当前登录账号收藏、删除文章并保留历史 | `article`、`user_account`、`learner`、`favorite_article`、`article_delete_history` |
| 近期分析 | `/pages/analysis` | 基于最新 20 篇真实文章统计主题、来源、分类并生成摘要 | `article`、`source_config`、`category` |
| 数据源管理 | `/pages/sources` | 新增 RSS 数据源，启用或停用采集来源 | `source_config` |
| 数据库作业展示页 | `/pages/database-demo` | 展示表数量、触发器、存储过程、视图，并可点击运行成功/失败演示 | 所有核心表、`vw_article_overview`、相关触发器和存储过程 |
| 系统状态 | `/pages/health` | 快速确认服务是否正常启动 | 应用健康检查 |
| 接口文档 | `/docs` | 查看 FastAPI 自动生成的接口说明 | API 路由 |

首页现在不是单纯的链接页，而是一个门户页：左侧“最新发布”会从最近真实文章中自动轮播切换，右侧显示文章总数、启用来源、采集运行次数、删除历史数量；下方提供常用入口和最近更新文章列表。近期分析页会读取最新获取的 20 篇真实文章，统计主题倾向、来源分布和分类分布。数据源管理页用于维护 `source_config`，以后新增真实 RSS 来源不需要再手动打开 Workbench 改表。数据库作业展示页提供“页面演示控制台”，管理员可以直接点击按钮运行触发器、事务删除、存储过程更新和视图查询演示，并看到返回结果；演示产生的 `demo.local` 临时文章会在演示后自动清理，不再混入正式内容。

## 你这次要的效果（已实现）

1. 文章标题点击后直接跳转来源 URL（如果该文章有 `source_url`）。
2. 文章列表页面提供收藏按钮。
3. 收藏是“按登录账号”独立维护：不同账号登录后，收藏状态不同。
4. 文章列表支持搜索和筛选：关键词、数据源、分类、收藏状态、排序方式。
5. 学习记录功能暂时下线，不影响当前系统使用。
6. 一次采集总量限制为 5（跨全部启用源，不是每个源 5 条）。
7. 采集运行会写入 `ingest_run_log`，可以看到新增、更新、跳过旧数据、失败数量。
8. 文章可以在页面删除，删除前会写入 `article_delete_history`。
9. 数据源可以在页面新增、启用、停用，采集任务只读取启用状态的数据源。
10. 支持用户账号登录，登录后收藏操作自动归属当前账号对应的 `learner`。
11. 管理类操作做了简单权限区分：`admin` 可运行采集、管理数据源、删除文章；`demo` 主要用于浏览和收藏。
12. 新增近期分析页：基于最新 20 篇真实文章生成近期主题、来源、分类和摘要。
13. 数据库演示页产生的临时文章会自动清理，正式页面只保留实际采集或录入的真实文章。

## 文章搜索与筛选

进入 `http://127.0.0.1:8000/pages/articles` 后，可以使用“搜索与筛选”区域：

| 筛选项 | 作用 |
| --- | --- |
| 关键词 | 在文章标题、摘要、关键词字段中模糊搜索 |
| 数据源 | 只看某一个 RSS 来源采集到的文章，页面显示中文来源名 |
| 分类 | 只看某个分类下的文章 |
| 收藏状态 | 登录后可筛选“我已收藏”或“我未收藏” |
| 排序 | 支持最近更新、发布日期新旧、标题 A-Z |

筛选条件会出现在 URL 参数里，所以刷新页面后结果仍然保留。收藏或删除文章后，也会回到当前筛选结果页。数据库展示页生成的 `demo.local` 演示文章和演示删除历史不会显示在日常文章列表中。

## 近期分析

进入 `http://127.0.0.1:8000/pages/analysis` 后，系统会读取 `article` 表中最新获取的 20 篇真实文章，不读取数据库演示产生的 `demo.local` 临时文章。

页面会展示：
- 纳入分析的文章数量
- 文章发布时间范围
- 最近一次入库更新时间
- 主题倾向，例如时政要闻、经济发展、民生保障、乡村振兴、生态文明、科技创新、国际交流
- 来源分布和分类统计
- 本次分析用到的文章样本

这个功能适合答辩时说明“系统不仅能采集和展示文章，还能基于数据库中的最新内容做简单的数据分析”。当前分析逻辑是本地规则统计，不依赖外部 AI 接口，因此课堂演示更稳定。

## 默认登录账号

系统会在初始化时创建两个演示账号：

| 角色 | 用户名 | 密码 | 说明 |
| --- | --- | --- | --- |
| 管理员 | `admin` | `admin123` | 可运行采集、管理数据源、删除文章、收藏文章 |
| 普通用户 | `demo` | `demo123` | 可浏览文章、打开原文、收藏文章 |

密码不会以明文保存到数据库，`user_account.password_hash` 保存的是 PBKDF2 哈希值。
登录页已经做成专门的全屏入口，点击“填入”可以快速写入演示账号，方便课堂展示和答辩。当前系统启用了登录门禁：未登录时不能访问首页、文章列表、数据源管理、数据库展示页等业务页面，会自动跳转到 `/login`；登录成功后会回到原本要访问的页面。

## 数据表说明

当前核心表：
- `category`
- `organization`
- `learner`（这里当用户使用）
- `user_account`（登录账号表，关联 `learner`）
- `source_config`（包含内部名称 `source_name` 和页面中文名 `source_display_name`）
- `article`
- `favorite_article`（新增：用户-文章收藏关系）
- `ingest_run_log`（采集运行历史）
- `article_delete_history`（文章删除历史）

## 快速运行（虚拟环境）

```powershell
python -m venv .venv
.venv\Scripts\Activate
pip install -r requirements.txt
```

如果 PowerShell 拦截激活脚本：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.venv\Scripts\Activate
```

## 数据库配置

编辑 [.env](C:/Users/ASUS/Desktop/数据库/.env)：

```env
DATABASE_URL=mysql+pymysql://root:your_password@localhost:3306/party_learning_system?charset=utf8mb4
SECRET_KEY=change-this-dev-secret
```

把 `your_password` 换成你的 MySQL 密码。
`SECRET_KEY` 用于签名登录 cookie，开发环境可以先用示例值，正式部署时应换成更长的随机字符串。

## 建表与种子数据

方式 A（推荐）：Workbench 里执行
- [sql/001_core_schema.sql](C:/Users/ASUS/Desktop/数据库/sql/001_core_schema.sql)
- [sql/002_seed_demo_data.sql](C:/Users/ASUS/Desktop/数据库/sql/002_seed_demo_data.sql)

方式 B：命令行

```powershell
python scripts/init_db.py
```

## 启动

```powershell
uvicorn party_learning.main:app --reload --app-dir src
```

## 主要代码位置

- 应用入口：[src/party_learning/main.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/main.py)
- 页面路由：[src/party_learning/api/routes/pages.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/api/routes/pages.py)
- 登录工具：[src/party_learning/core/auth.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/core/auth.py)
- 账号仓储：[src/party_learning/repositories/user_account_repository.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/repositories/user_account_repository.py)
- 收藏仓储：[src/party_learning/repositories/favorite_repository.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/repositories/favorite_repository.py)
- 文章仓储：[src/party_learning/repositories/article_repository.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/repositories/article_repository.py)
- 采集服务：[src/party_learning/services/ingest_service.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/services/ingest_service.py)
- 数据源仓储：[src/party_learning/repositories/source_repository.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/repositories/source_repository.py)
- 收藏模型：[src/party_learning/models/favorite_article.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/models/favorite_article.py)
- 采集历史模型：[src/party_learning/models/ingest_run_log.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/models/ingest_run_log.py)
- 删除历史模型：[src/party_learning/models/article_delete_history.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/models/article_delete_history.py)
- 账号模型：[src/party_learning/models/user_account.py](C:/Users/ASUS/Desktop/数据库/src/party_learning/models/user_account.py)
- 文章页面模板：[src/party_learning/templates/articles.html](C:/Users/ASUS/Desktop/数据库/src/party_learning/templates/articles.html)
- 近期分析模板：[src/party_learning/templates/analysis.html](C:/Users/ASUS/Desktop/数据库/src/party_learning/templates/analysis.html)
- 登录页面模板：[src/party_learning/templates/login.html](C:/Users/ASUS/Desktop/数据库/src/party_learning/templates/login.html)
- 数据源管理模板：[src/party_learning/templates/sources.html](C:/Users/ASUS/Desktop/数据库/src/party_learning/templates/sources.html)
- 数据库作业展示模板：[src/party_learning/templates/database_demo.html](C:/Users/ASUS/Desktop/数据库/src/party_learning/templates/database_demo.html)
