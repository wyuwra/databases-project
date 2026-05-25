# 数据库表与高级操作说明

本文档用于说明当前数据库大作业项目中的核心表、表之间的关系，以及四项数据库高级操作的设计与验收方式。

## 一、当前数据库整体功能

本系统是一个文章学习与收藏平台，当前核心功能包括：

1. 从 RSS 数据源采集真实文章。
2. 将文章保存到 MySQL 数据库。
3. 在网页中展示文章列表。
4. 点击文章标题跳转到原始文章网址。
5. 支持不同用户分别收藏文章。
6. 支持删除已有文章，并保存删除历史。
7. 记录每次采集运行结果，便于判断采集是否有新增数据。
8. 支持用户账号登录，收藏操作自动绑定到当前登录账号对应的学习者。
9. 管理员账号负责采集、数据源维护和删除文章，普通账号负责浏览与收藏。
10. 基于最新 20 篇真实文章生成近期情况分析，展示主题倾向、来源分布和分类统计。

当前数据库名为 `party_learning_system`，核心业务表共有 9 张：

| 表名 | 作用 |
| --- | --- |
| `category` | 文章分类表 |
| `organization` | 组织信息表 |
| `learner` | 用户/学习者表 |
| `user_account` | 登录账号表 |
| `source_config` | 数据源配置表 |
| `article` | 文章主表 |
| `favorite_article` | 用户收藏文章关系表 |
| `ingest_run_log` | 采集运行历史表 |
| `article_delete_history` | 文章删除历史表 |

高级数据库对象包括：

| 对象名 | 类型 | 作用 |
| --- | --- | --- |
| `trg_article_before_insert_validate` | 触发器 | 插入文章前校验数据合法性 |
| `sp_delete_source_with_articles` | 存储过程 | 事务性删除数据源、文章、收藏 |
| `sp_update_article_with_source` | 存储过程 | 事务性更新文章与关联数据源 |
| `vw_article_overview` | 视图 | 汇总文章、分类、组织、来源、收藏数 |

相关 SQL 文件：

| 文件 | 作用 |
| --- | --- |
| `sql/001_core_schema.sql` | 创建核心表结构 |
| `sql/002_seed_demo_data.sql` | 插入基础演示数据与 RSS 数据源 |
| `sql/003_advanced_ops.sql` | 创建触发器、存储过程、视图 |
| `sql/004_advanced_ops_demo.sql` | 演示四项高级数据库操作的成功与失败情况 |

## 二、表结构说明

## 1. `category`：文章分类表

`category` 用于保存文章分类，例如新闻、政策、学习资料等。当前演示数据中使用 `news` 作为默认分类。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `category_id` | 分类主键，自增 |
| `category_name` | 分类名称，唯一 |
| `description` | 分类说明 |
| `sort_order` | 排序字段 |
| `status` | 状态，`1` 表示启用 |

关系：

`article.category_id` 外键关联 `category.category_id`。一条分类可以对应多篇文章。

## 2. `organization`：组织信息表

`organization` 用于保存文章所属组织或发布归属。课程项目中可理解为学院、党支部、部门等。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `org_id` | 组织主键，自增 |
| `org_name` | 组织名称，唯一 |
| `org_type` | 组织类型 |
| `parent_org_id` | 上级组织 ID，自关联 |
| `contact_person` | 联系人 |
| `phone` | 联系电话 |
| `remark` | 备注 |

关系：

`article.org_id` 外键关联 `organization.org_id`。一个组织可以对应多篇文章。

## 3. `learner`：用户/学习者表

`learner` 当前作为系统用户表使用。收藏功能按 `learner_id` 区分，不同用户可以有不同收藏列表。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `learner_id` | 用户主键，自增 |
| `learner_name` | 用户姓名 |
| `gender` | 性别 |
| `department` | 所属部门 |
| `party_branch` | 所属支部 |
| `phone` | 电话 |
| `status` | 状态，`1` 表示启用 |

关系：

`favorite_article.learner_id` 外键关联 `learner.learner_id`。一个用户可以收藏多篇文章。

## 3.1. `user_account`：登录账号表

`user_account` 用于保存系统登录账号。它和 `learner` 分开设计：`learner` 保存学习者资料，`user_account` 保存登录用户名、密码哈希、角色和账号状态。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `account_id` | 账号主键，自增 |
| `learner_id` | 关联的学习者 ID，唯一 |
| `username` | 登录用户名，唯一 |
| `password_hash` | 密码哈希，不能保存明文密码 |
| `role` | 账号角色，例如 `admin`、`user` |
| `is_active` | 是否启用，`1` 表示启用 |
| `last_login_at` | 最近登录时间 |
| `created_at` | 创建时间 |
| `updated_at` | 更新时间 |

关系：

`user_account.learner_id` 外键关联 `learner.learner_id`。当前设计是一名学习者对应一个登录账号。文章收藏仍然通过 `favorite_article.learner_id` 关联学习者，因此登录后收藏会自动归属当前账号对应的学习者。

当前页面层使用 `role` 做简单权限区分：`admin` 账号可以运行采集、维护数据源和删除文章；`user` 账号可以浏览文章和收藏文章。这样既能演示登录账号表，也能说明不同用户角色对业务操作范围的影响。

## 4. `source_config`：数据源配置表

`source_config` 用于配置文章采集来源。当前系统支持 RSS 类型数据源，演示数据中包含人民网和 China Daily RSS。

为了让页面更适合展示，数据源采用“双名称”设计：`source_name` 保存稳定的英文内部编码，方便程序识别和去重；`source_display_name` 保存中文展示名，页面优先显示这个字段。

现在该表已经不只通过 SQL 手工维护，也可以在网页 `/pages/sources` 中维护。页面支持新增数据源、启用数据源、停用数据源；采集服务只会读取 `is_enabled = 1` 的数据源。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `source_id` | 数据源主键，自增 |
| `source_name` | 数据源名称，唯一 |
| `source_display_name` | 页面展示名称，例如 `人民网-时政` |
| `source_url` | 数据源地址 |
| `source_type` | 数据源类型，例如 `rss` |
| `is_enabled` | 是否启用，`1` 表示启用 |
| `fetch_interval_minutes` | 采集间隔，单位分钟 |
| `parser_name` | 解析器名称 |
| `remark` | 备注 |

关系：

`article.source_id` 外键关联 `source_config.source_id`。一个数据源可以采集出多篇文章。

## 5. `article`：文章主表

`article` 是系统核心业务表，用于保存采集或手工录入的文章信息。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `article_id` | 文章主键，自增 |
| `title` | 文章标题 |
| `publish_date` | 发布日期 |
| `author_name` | 作者 |
| `keyword_text` | 关键词 |
| `summary` | 摘要 |
| `content` | 内容 |
| `source_url` | 原文链接，设置唯一约束避免重复采集 |
| `source_id` | 来源数据源 ID |
| `category_id` | 分类 ID |
| `org_id` | 组织 ID |
| `sync_status` | 同步状态，如 `synced`、`manual`、`reviewed` |
| `is_manual` | 是否手动录入 |
| `is_key_article` | 是否重点文章 |
| `study_count` | 学习次数 |
| `click_count` | 点击次数 |
| `editor_note` | 编辑备注 |
| `created_at` | 创建时间 |
| `updated_at` | 更新时间 |

关系：

`article` 同时关联 `category`、`organization`、`source_config`。`favorite_article.article_id` 也会关联到 `article.article_id`。

## 6. `favorite_article`：用户收藏文章关系表

`favorite_article` 用于保存用户与文章之间的收藏关系。它不是文章本身，而是“哪个用户收藏了哪篇文章”的关系表。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `favorite_id` | 收藏记录主键，自增 |
| `learner_id` | 用户 ID |
| `article_id` | 文章 ID |
| `created_at` | 收藏时间 |

约束：

`learner_id` 和 `article_id` 组成唯一约束 `uq_favorite_learner_article`，保证同一个用户不能重复收藏同一篇文章。

关系：

`favorite_article.learner_id` 关联 `learner.learner_id`。

`favorite_article.article_id` 关联 `article.article_id`。

## 7. `ingest_run_log`：采集运行历史表

`ingest_run_log` 用于保存每次点击“运行采集”后的汇总结果。它解决的是“采集是否真的执行过、这次新增了多少、跳过了多少旧数据”的追踪问题。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `run_id` | 采集运行记录主键，自增 |
| `started_at` | 采集开始时间 |
| `finished_at` | 采集结束时间 |
| `total_fetched_count` | 本次实际进入入库处理流程的文章数 |
| `total_inserted_count` | 本次新增文章数 |
| `total_updated_count` | 本次更新文章数 |
| `total_skipped_existing_count` | 因为原文链接已存在而跳过的文章数 |
| `total_failed_count` | 失败数量 |
| `status` | 本次采集状态，如 `success`、`failed` |
| `message` | 运行说明 |

设计说明：

系统现在不会每次都重复处理 RSS 前 5 条旧文章，而是先根据 `article.source_url` 判断文章是否已存在。已存在的文章会计入 `total_skipped_existing_count`，系统会继续从 RSS 列表中寻找新的文章，直到本次最多处理 5 条新数据。

## 8. `article_delete_history`：文章删除历史表

`article_delete_history` 用于保存文章删除时的快照。文章从 `article` 表删除后，仍然可以在该表中追溯原文章 ID、标题、来源链接、删除时间、删除用户和删除原因。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `delete_id` | 删除历史主键，自增 |
| `article_id` | 被删除文章的原 ID |
| `title` | 被删除文章标题快照 |
| `source_url` | 被删除文章原文链接快照 |
| `source_id` | 被删除文章来源 ID 快照 |
| `category_id` | 被删除文章分类 ID 快照 |
| `org_id` | 被删除文章组织 ID 快照 |
| `publish_date` | 被删除文章发布日期快照 |
| `sync_status` | 被删除文章同步状态快照 |
| `favorite_count` | 删除前该文章被收藏次数 |
| `deleted_by_learner_id` | 执行删除的用户 ID |
| `delete_reason` | 删除原因 |
| `deleted_at` | 删除时间 |

关系：

`article_delete_history.deleted_by_learner_id` 外键关联 `learner.learner_id`。

删除流程：

1. 页面点击删除文章。
2. 系统读取文章当前信息和收藏数量。
3. 先写入 `article_delete_history`。
4. 删除该文章对应的 `favorite_article` 收藏记录。
5. 删除 `article` 中的文章记录。
6. 删除历史保留，不随文章删除而丢失。

## 三、四项高级数据库操作

## 1. 跨多张表并带事务的删除操作

对应对象：

`sp_delete_source_with_articles`

涉及表：

`source_config`、`article`、`favorite_article`

设计目的：

删除一个数据源时，必须同时删除该数据源下的文章，以及这些文章对应的收藏记录。这个过程必须保证原子性：要么全部删除成功，要么全部回滚。

核心逻辑：

1. 开启事务。
2. 校验 `source_config` 中是否存在指定数据源。
3. 删除该数据源文章对应的 `favorite_article` 收藏记录。
4. 删除该数据源对应的 `article` 文章记录。
5. 删除 `source_config` 中的数据源记录。
6. 提交事务。
7. 如果任一步失败，执行 `ROLLBACK`。

成功演示：

在 `sql/004_advanced_ops_demo.sql` 中，`delete_success_before` 会显示删除前 3 类数据都存在，执行 `CALL sp_delete_source_with_articles(...)` 后，`delete_success_after` 会显示数据源、文章、收藏数量都变为 0。

失败演示：

`sp_demo_delete_rollback` 会故意在删除收藏和文章后抛出错误。由于事务回滚，`delete_failure_after_rollback` 查询结果中数据源、文章、收藏仍然存在，证明删除操作具备原子性。

## 2. 通过触发器完成数据校验的添加操作

对应对象：

`trg_article_before_insert_validate`

涉及表：

`article`、`category`、`organization`、`source_config`

设计目的：

插入文章前自动检查数据是否合法，避免非法文章进入数据库。

校验规则：

1. `title` 不能为空。
2. `publish_date` 不能为空。
3. `publish_date` 不能晚于当前日期。
4. `source_url` 如果存在，必须以 `http://` 或 `https://` 开头。
5. `category_id` 必须引用一个启用状态的分类。
6. `org_id` 必须引用一个已存在组织。
7. `source_id` 如果存在，必须引用一个已存在数据源。

成功演示：

`sql/004_advanced_ops_demo.sql` 中 `trigger_insert_success` 插入一条合法文章，触发器允许插入。

失败演示：

`sp_demo_trigger_insert_failure` 尝试插入空标题、未来日期、非法 URL 的文章。触发器会抛出错误并拒绝插入。随后 `trigger_failure_row_count` 显示非法记录数量为 0。

## 3. 跨多张关联表并用存储过程封装的更新操作

对应对象：

`sp_update_article_with_source`

涉及表：

`article`、`category`、`organization`、`source_config`

设计目的：

将文章更新和关联数据源更新封装到一个存储过程中，确保多个表的更新逻辑一致，并通过事务保证原子性。

核心逻辑：

1. 开启事务。
2. 校验文章是否存在。
3. 校验目标分类是否存在且启用。
4. 校验目标组织是否存在。
5. 校验采集间隔必须大于 0。
6. 更新 `article` 的分类、组织、同步状态、编辑备注。
7. 更新该文章关联 `source_config` 的采集间隔和解析器名称。
8. 提交事务。
9. 如果任一步失败，执行 `ROLLBACK`。

成功演示：

`sql/004_advanced_ops_demo.sql` 中 `update_success_after` 会展示文章分类、组织、状态、备注，以及关联数据源的采集间隔和解析器名称均已更新。

失败演示：

`sp_demo_update_failure` 使用不存在的分类 ID 和非法采集间隔调用存储过程。存储过程抛出错误并回滚。`update_failure_after_rollback` 会显示数据仍保持成功演示后的状态，没有被失败操作污染。

## 4. 多表关联视图及基于视图的查询操作

对应对象：

`vw_article_overview`

涉及表：

`article`、`category`、`organization`、`source_config`、`favorite_article`

设计目的：

将文章展示常用信息封装成视图，查询时不需要每次手写多表连接。

视图包含信息：

1. 文章基础信息：标题、发布日期、状态、原文链接、创建时间、更新时间。
2. 分类信息：分类 ID、分类名称。
3. 组织信息：组织 ID、组织名称、组织类型。
4. 数据源信息：数据源 ID、名称、类型、启用状态。
5. 收藏统计：每篇文章的收藏数量。

演示查询：

`sql/004_advanced_ops_demo.sql` 中所有 `view_` 开头的查询都基于 `vw_article_overview` 执行。

包括：

1. `view_recent_articles`：查询最近更新文章。
2. `view_favorite_top`：查询收藏数靠前文章。
3. `view_rss_synced_articles`：查询 RSS 类型来源文章。

## 四、推荐验收执行顺序

在 MySQL Workbench 中按顺序执行：

```sql
-- 1. 重建核心表
SOURCE sql/001_core_schema.sql;

-- 2. 插入基础数据和 RSS 数据源
SOURCE sql/002_seed_demo_data.sql;

-- 3. 创建触发器、存储过程、视图
SOURCE sql/003_advanced_ops.sql;

-- 4. 运行高级操作演示
SOURCE sql/004_advanced_ops_demo.sql;
```

如果 Workbench 不支持相对路径 `SOURCE`，可以直接打开这四个 SQL 文件，按顺序点击执行。

## 五、验收时可以重点说明的点

1. 删除操作不是单表删除，而是通过事务同时影响 `source_config`、`article`、`favorite_article`。
2. 添加操作不是只依赖应用代码，而是在数据库层通过触发器校验。
3. 更新操作不是普通 `UPDATE`，而是通过存储过程封装多表更新，并带事务回滚。
4. 查询操作不是直接查基础表，而是先创建多表视图 `vw_article_overview`，再基于视图查询。
5. 成功与失败演示都放在 `sql/004_advanced_ops_demo.sql` 中，便于课堂或验收时逐段展示。

## 六、页面展示与数据库表的对应关系

为了方便验收时说明“网页上看到的数据来自哪里”，当前页面和数据库对象的对应关系如下。

| 页面区域 | 页面路径 | 数据来源 | 说明 |
| --- | --- | --- | --- |
| 首页最新发布轮播 | `/` | `article` | 按更新时间取最近多篇文章，前端自动轮流切换，标题可跳转到 `source_url`。 |
| 首页统计卡片 | `/` | `article`、`source_config`、`ingest_run_log`、`article_delete_history` | 展示文章总数、启用来源数、采集次数、删除历史数量。 |
| 首页最近更新 | `/` | `article` | 展示最近更新的文章，便于说明采集入库后的展示效果。 |
| 登录页 | `/login` | `user_account`、`learner` | 使用账号密码登录；未登录访问业务页面会先跳转到这里。 |
| 文章列表 | `/pages/articles` | `article`、`source_config`、`category`、`user_account` | 展示正式文章，支持关键词、来源、分类、收藏状态筛选；数据库演示数据默认隐藏。 |
| 用户收藏 | `/pages/articles` | `user_account`、`learner`、`favorite_article`、`article` | 收藏归属于当前登录账号对应的学习者，不同账号收藏状态独立。 |
| 删除历史 | `/pages/articles` | `article_delete_history`、`learner` | 删除文章前保存快照，保留标题、原文链接、删除人和删除原因。 |
| 数据源管理 | `/pages/sources` | `source_config` | 新增 RSS 来源，控制某个来源是否参与后续采集。 |
| 近期分析 | `/pages/analysis` | `article`、`source_config`、`category` | 读取最新 20 篇真实文章，统计主题、来源、分类，并生成一段近期情况摘要。 |
| 数据库作业展示页 | `/pages/database-demo` | `information_schema`、核心业务表、`vw_article_overview`、触发器、存储过程 | 展示表数量、对象状态，并提供按钮直接运行成功/失败演示。 |

验收时可以这样解释页面逻辑：

1. 首页负责展示系统整体状态，不直接做复杂操作。
2. 文章列表负责日常业务操作，包括查看原文、收藏和删除。
3. 数据源管理页负责维护采集入口，后续想接入更多真实数据时只需要新增 RSS 地址。
4. 近期分析页负责把最新文章转换成可读的统计结论，说明系统具备“采集后分析”的扩展能力。
5. 数据库作业展示页负责证明数据库高级操作已经落地，包括事务删除、触发器校验、存储过程更新和视图查询；管理员可以在页面上直接点击按钮运行演示并查看结果。
6. `article` 是展示和分析的核心表，`source_config` 负责采集来源，`user_account` 负责登录身份，`favorite_article` 负责用户个性化收藏，`article_delete_history` 和 `ingest_run_log` 负责可追溯性。

## 七、近期分析功能与演示数据清理

近期分析页面对应路径为 `/pages/analysis`。它不新增数据库表，而是直接复用已有的 `article`、`source_config`、`category` 三类数据：

| 数据来源 | 在分析中的作用 |
| --- | --- |
| `article.title`、`article.summary`、`article.keyword_text`、`article.content` | 用于提取主题倾向 |
| `article.publish_date`、`article.updated_at` | 用于判断发布时间范围和最近入库更新时间 |
| `article.source_id`、`source_config.source_display_name` | 用于统计文章来源分布 |
| `article.category_id`、`category.category_name` | 用于统计文章分类分布 |

当前分析逻辑采用本地规则统计，不调用外部 AI 接口。系统会按 `article.updated_at` 取最新 20 篇真实文章，然后根据关键词把文章归入“时政要闻、经济发展、民生保障、乡村振兴、生态文明、科技创新、国际交流”等主题方向。这样做的好处是课堂演示更稳定，也能清楚说明分析结果来自数据库字段。

为了避免数据库作业演示污染正式内容，页面演示中临时生成的数据统一使用 `https://demo.local/` 或 `ftp://demo.local/` 作为来源链接。系统现在在运行数据库演示前后都会自动清理这些临时数据：

| 清理对象 | 清理规则 |
| --- | --- |
| `favorite_article` | 如果收藏对应的文章是 `demo.local` 临时文章，则删除收藏关系 |
| `article` | 删除 `source_url` 以 `https://demo.local/` 或 `ftp://demo.local/` 开头的文章 |
| `article_delete_history` | 删除 `source_url` 为 `demo.local` 的演示删除历史 |
| `source_config` | 删除演示创建的 `demo.local` 数据源以及 `advanced_`、`page_` 前缀的临时来源 |

因此，首页、文章列表和近期分析页展示的都是实际采集或真实录入的文章；数据库展示页仍然可以运行成功/失败演示，但演示结束后不会留下临时文章。
