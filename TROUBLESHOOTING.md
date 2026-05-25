# 常见问题排查（本项目实战版）

这个文件整理的是你在本项目里真实遇到过的问题，按“现象 -> 原因 -> 解决”写，方便后续快速定位。

## 1. `python scripts/init_db.py` 卡住或报错

### 现象
- 运行 `python scripts/init_db.py` 后一直不成功
- 或打印数据库连接相关报错

### 常见原因
- MySQL 没启动
- `.env` 里的账号密码错误
- 依赖没装完整

### 解决
1. 确认 MySQL 服务已启动。
2. 检查 [.env](C:/Users/ASUS/Desktop/数据库/.env)：
   `DATABASE_URL=mysql+pymysql://用户名:密码@localhost:3306/party_learning_system?charset=utf8mb4`
3. 在虚拟环境中重装依赖：
   ```powershell
   pip install -r requirements.txt
   ```

## 2. `cryptography package is required`

### 现象
- 报错包含：
  `RuntimeError: 'cryptography' package is required for sha256_password or caching_sha2_password auth methods`

### 原因
- MySQL 认证方式是 `caching_sha2_password`，但环境里缺少 `cryptography`。

### 解决
```powershell
pip install cryptography
```

## 3. `Access denied for user 'root'@'localhost'`

### 现象
- 报错包含：
  `OperationalError: (1045, "Access denied for user 'root'@'localhost' ...")`

### 原因
- 用户名或密码错误
- 实际登录 Workbench 的账号并不是 `root`
- 密码中有特殊字符且未 URL 编码

### 解决
1. 用你在 Workbench 里能登录的账号密码更新 `.env`。
2. 如果密码包含 `@ : / ? # %` 等字符，需要 URL 编码。

## 4. 访问 `/` 返回 404

### 现象
- 日志出现：
  `GET / 404 Not Found`

### 原因
- 当时还没有首页路由（只定义了 API 路由）。

### 解决
- 现在已经补了首页和页面路由，重启服务即可：
  ```powershell
  uvicorn party_learning.main:app --reload --app-dir src
  ```
- 可访问：
  - `http://127.0.0.1:8000/`
  - `http://127.0.0.1:8000/pages/articles`
  - `http://127.0.0.1:8000/pages/health`

## 5. `TypeError: unhashable type: 'dict'`（模板渲染）

### 现象
- 页面渲染时报错：
  `TypeError: unhashable type: 'dict'`

### 原因
- `TemplateResponse` 参数顺序与当前 `starlette` 版本不一致。

### 解决
- 用新版参数顺序：
  `TemplateResponse(request, "template_name.html", context)`

## 6. `Unknown column 'source_config.fetch_interval_minutes'`

### 现象
- 报错包含：
  `Unknown column 'source_config.fetch_interval_minutes' in 'field list'`

### 原因
- 代码模型是新结构，但数据库里的 `source_config` 还是旧表结构。
- `create_all()` 不会自动给已存在表补字段。

### 解决（推荐：不丢数据）
```sql
USE party_learning_system;

ALTER TABLE source_config
  ADD COLUMN fetch_interval_minutes INT NOT NULL DEFAULT 60 AFTER is_enabled,
  ADD COLUMN parser_name VARCHAR(100) NULL AFTER fetch_interval_minutes;

ALTER TABLE source_config
  MODIFY source_url VARCHAR(500) NOT NULL,
  MODIFY remark TEXT NULL;
```

## 7. PowerShell 无法激活虚拟环境

### 现象
- 执行 `.venv\Scripts\Activate` 被策略拦截

### 解决
```powershell
Set-ExecutionPolicy -Scope Process Bypass
.venv\Scripts\Activate
```

## 8. 快速自检命令

每次遇到不确定问题，可以按这个顺序快速检查：

1. 虚拟环境是否激活（命令行前缀是否有 `(.venv)`）。
2. 依赖是否完整：
   ```powershell
   pip install -r requirements.txt
   ```
3. 数据库连接是否正确（检查 `.env`）。
4. 建表脚本是否成功：
   ```powershell
   python scripts/init_db.py
   ```
5. 服务是否启动：
   ```powershell
   uvicorn party_learning.main:app --reload --app-dir src
   ```
6. 页面与接口检查：
   - `http://127.0.0.1:8000/health`
   - `http://127.0.0.1:8000/pages/health`
   - `http://127.0.0.1:8000/docs`

## 9. PowerShell 里中文显示成乱码

### 现象

用 `Get-Content README.md` 或查看命令输出时，中文可能显示成类似 `æ•°æ®åº“` 的乱码。

### 原因

项目文件本身是 UTF-8 编码，但当前 PowerShell 控制台输出编码不一定按 UTF-8 显示。这个问题通常只影响终端显示，不代表文件内容损坏。

### 解决

可以优先在 VS Code 里查看 Markdown 文件。如果必须在 PowerShell 查看，可以尝试：

```powershell
chcp 65001
Get-Content -Encoding UTF8 README.md
```

如果仍然显示异常，以 VS Code 中的文件内容为准。

## 10. 首页没有数据显示

### 现象

访问 `http://127.0.0.1:8000/` 时首页可以打开，但最新文章和最近更新为空。

### 常见原因

1. 只建了表，还没有执行 `sql/002_seed_demo_data.sql`。
2. 数据源表有数据，但还没有点击“运行采集”。
3. 采集运行过，但 RSS 前面的文章已经存在，本次没有新增数据。
4. 当前连接的数据库不是 `.env` 里期望的 `party_learning_system`。

### 排查

在 MySQL Workbench 中执行：

```sql
USE party_learning_system;
SELECT COUNT(*) FROM article;
SELECT COUNT(*) FROM source_config WHERE is_enabled = 1;
SELECT * FROM ingest_run_log ORDER BY run_id DESC LIMIT 5;
```

如果 `article` 为 0，先运行采集；如果 `source_config` 为 0，先执行种子数据 SQL；如果 `ingest_run_log` 有记录但新增数为 0，说明系统运行了采集，只是没有抓到新的未入库文章。

## 11. 数据源管理页新增后采集不到数据

### 现象

在 `/pages/sources` 新增了 RSS 地址，但点击“运行一次采集”后文章列表没有新增内容。

### 常见原因

1. 新增的数据源是停用状态。
2. RSS 地址不是标准 XML/RSS 格式。
3. RSS 地址可以在浏览器打开，但返回内容里没有 `<item>` 节点。
4. 该 RSS 的前面文章已经入库，系统会跳过已存在的 `source_url`。
5. 网络请求超时或目标网站临时不可用。

### 排查

先确认数据源启用状态：

```sql
USE party_learning_system;
SELECT source_id, source_name, source_url, source_type, is_enabled
FROM source_config
ORDER BY source_id DESC;
```

再查看最近采集记录：

```sql
SELECT *
FROM ingest_run_log
ORDER BY run_id DESC
LIMIT 5;
```

如果 `total_skipped_existing_count` 很高而 `total_inserted_count` 为 0，说明采集服务是运行过的，只是没有发现新的未入库文章。

## 12. 登录页打不开或默认账号无法登录

### 现象

- 访问 `/login` 后登录失败
- 或报错提示 `user_account` 表不存在
- 或登录后收藏仍然提示需要登录

### 常见原因

1. 数据库还没有创建新的 `user_account` 表。
2. 修改代码后没有重启 `uvicorn`。
3. `.env` 里的 `SECRET_KEY` 被改过，旧登录 cookie 失效。
4. 浏览器里保留了旧 cookie。

### 解决

先重新初始化表结构或让应用启动时自动补表：

```powershell
python scripts/init_db.py
uvicorn party_learning.main:app --reload --app-dir src
```

默认账号：

| 用户名 | 密码 | 角色 |
| --- | --- | --- |
| `admin` | `admin123` | 管理员 |
| `demo` | `demo123` | 普通用户 |

其中 `admin` 可以运行采集、管理数据源和删除文章；`demo` 主要用于浏览和收藏。如果页面提示“没有权限”，通常是当前登录的是普通用户。

如果仍然登录异常，可以清理浏览器当前站点 cookie，或者换一个无痕窗口重新访问 `http://127.0.0.1:8000/login`。

## 13. 数据库展示页只有对象状态，没有演示效果

### 现象

打开 `/pages/database-demo` 后，只看到表数量、触发器、存储过程和视图是否存在，但不能直接演示成功/失败效果。

### 原因

旧版本页面只负责展示对象状态，真正的演示 SQL 写在 `sql/004_advanced_ops_demo.sql` 里，没有接到网页按钮上。

### 解决

现在页面已经加入“页面演示控制台”。使用管理员账号登录后访问：

```text
http://127.0.0.1:8000/pages/database-demo
```

如果按钮区域提示没有权限，请用 `admin / admin123` 登录。如果按钮运行后提示对象未创建，请先在 MySQL Workbench 中执行：

```sql
sql/003_advanced_ops.sql
```

如果整个页面打不开或出现 500，优先做三件事：

1. 重启 FastAPI，让最新代码生效：
   ```powershell
   uvicorn party_learning.main:app --reload --app-dir src
   ```
2. 重新补建基础表：
   ```powershell
   python scripts/init_db.py
   ```
3. 再执行高级数据库对象脚本：
   ```sql
   sql/003_advanced_ops.sql
   ```

当前版本已经做了容错：如果某张表没建，展示页会显示 `missing`，不会因为统计表数量失败而直接打不开。

## 14. 文章筛选后看不到收藏结果

### 现象

在文章列表选择“我已收藏”后，结果为空，或者收藏按钮操作后页面看起来没有变化。

### 常见原因

1. 当前没有登录账号。
2. 当前登录账号确实还没有收藏文章。
3. 筛选条件过多，例如同时选择了某个来源、分类和“我已收藏”，交集为空。

### 解决

1. 先登录 `admin / admin123` 或 `demo / demo123`。
2. 在文章列表中先收藏一篇文章。
3. 再选择“收藏状态 -> 我已收藏”。
4. 如果仍然没有结果，点击“重置”，再单独筛选收藏状态。

## 15. 近期分析没有数据或数据太少

### 现象

打开 `/pages/analysis` 后，提示没有真实文章，或者分析样本不足 20 篇。

### 原因

近期分析只读取 `article` 表中最新获取的真实文章，不读取数据库作业演示产生的 `demo.local` 临时文章。这样可以保证答辩展示的是实际采集内容，而不是演示用假数据。

### 解决

1. 使用 `admin / admin123` 登录。
2. 点击右上角“运行采集”。
3. 回到 `/pages/analysis` 查看统计结果。
4. 如果采集后仍然太少，说明当前 RSS 源里的新文章已经被采过了，可以到 `/pages/sources` 新增更多真实 RSS 来源。

## 16. 数据库演示文章为什么消失了

### 现象

在 `/pages/database-demo` 点击运行演示后，演示显示成功，但文章列表或近期分析里看不到演示文章。

### 原因

这是当前版本的预期行为。数据库演示会临时生成 `https://demo.local/` 或 `ftp://demo.local/` 开头的数据，用来证明触发器、事务、存储过程和视图能运行。为了不污染正式文章，系统会在演示前后自动清理这些临时数据。

### 说明

正式内容页面只保留真实采集或真实录入的文章；数据库演示页仍然能展示成功/失败结果，但不会把临时文章长期留在数据库中。
