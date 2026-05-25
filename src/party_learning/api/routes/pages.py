from collections import Counter
from pathlib import Path
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, quote

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from party_learning.core.auth import (
    AUTH_COOKIE_NAME,
    auth_context_processor,
    create_auth_cookie_value,
    read_auth_cookie,
)
from party_learning.db.session import get_db
from party_learning.models.article import Article
from party_learning.models.article_delete_history import ArticleDeleteHistory
from party_learning.models.ingest_run_log import IngestRunLog
from party_learning.repositories.article_repository import ArticleRepository
from party_learning.repositories.favorite_repository import FavoriteRepository
from party_learning.repositories.learner_repository import LearnerRepository
from party_learning.repositories.source_repository import SourceRepository
from party_learning.repositories.user_account_repository import UserAccountRepository
from party_learning.services.ingest_service import IngestService

router = APIRouter(tags=["pages"])
templates = Jinja2Templates(
    directory=str(Path(__file__).resolve().parents[2] / "templates"),
    context_processors=[auth_context_processor],
)


@router.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    article_repo = ArticleRepository(db)
    source_repo = SourceRepository(db)
    recent_articles = article_repo.list_recent_real(limit=8)
    latest_article = recent_articles[0] if recent_articles else None
    context = {
        "request": request,
        "page_title": "Home",
        "article_count": article_repo.count_real(),
        "source_count": source_repo.count_enabled(),
        "recent_articles": recent_articles,
        "latest_article": latest_article,
        "manual_count": int(
            db.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM article
                    WHERE is_manual = 1
                      AND (source_url IS NULL OR source_url NOT LIKE 'https://demo.local/%')
                      AND (source_url IS NULL OR source_url NOT LIKE 'ftp://demo.local/%')
                    """
                )
            ).scalar()
            or 0
        ),
        "ingest_run_count": int(db.query(IngestRunLog).count()),
        "delete_history_count": int(
            db.execute(
                text(
                    """
                    SELECT COUNT(*)
                    FROM article_delete_history
                    WHERE (source_url IS NULL OR source_url NOT LIKE 'https://demo.local/%')
                      AND (source_url IS NULL OR source_url NOT LIKE 'ftp://demo.local/%')
                    """
                )
            ).scalar()
            or 0
        ),
        "latest_update": latest_article.updated_at if latest_article else None,
    }
    return templates.TemplateResponse(request, "home.html", context)


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request) -> HTMLResponse:
    next_url = _safe_next_url(request.query_params.get("next") or "/")
    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "request": request,
            "page_title": "Login",
            "next_url": next_url,
            "msg": request.query_params.get("msg"),
        },
    )


@router.post("/login")
async def login_action(request: Request, db: Session = Depends(get_db)) -> RedirectResponse:
    raw = (await request.body()).decode("utf-8", errors="ignore")
    payload = parse_qs(raw)

    username = (payload.get("username") or [""])[0].strip()
    password = (payload.get("password") or [""])[0]
    next_url = _safe_next_url((payload.get("next_url") or ["/"])[0] or "/")

    account = UserAccountRepository(db).authenticate(username=username, password=password)
    if account is None:
        return RedirectResponse(
            url=f"/login?msg=login_failed&next={quote(next_url)}",
            status_code=303,
        )

    cookie_value = create_auth_cookie_value(
        account_id=account.account_id,
        learner_id=account.learner_id,
        username=account.username,
        role=account.role,
    )
    response = RedirectResponse(url=next_url, status_code=303)
    response.set_cookie(
        AUTH_COOKIE_NAME,
        cookie_value,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 8,
    )
    return response


@router.post("/logout")
async def logout_action() -> RedirectResponse:
    response = RedirectResponse(url="/login?msg=logout_success", status_code=303)
    response.delete_cookie(AUTH_COOKIE_NAME)
    return response


@router.get("/pages/health", response_class=HTMLResponse)
def health_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "health.html",
        {
            "request": request,
            "page_title": "System Health",
            "status": "ok",
            "message": "Service is running normally and API endpoints are available.",
        },
    )


@router.get("/pages/database-demo", response_class=HTMLResponse)
def database_demo_page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "database_demo.html",
        _database_demo_context(request=request, db=db),
    )


@router.post("/pages/database-demo/run", response_class=HTMLResponse)
async def run_database_demo(request: Request, db: Session = Depends(get_db)) -> Response:
    current_account = read_auth_cookie(request)
    if current_account is None:
        return RedirectResponse(url="/login?msg=login_required&next=/pages/database-demo", status_code=303)
    if current_account.get("role") != "admin":
        context = _database_demo_context(
            request=request,
            db=db,
            demo_result={
                "status": "warning",
                "title": "没有演示权限",
                "message": "数据库高级操作演示会写入或修改演示数据，请使用 admin 管理员账号执行。",
                "rows": [],
            },
        )
        return templates.TemplateResponse(request, "database_demo.html", context)

    raw = (await request.body()).decode("utf-8", errors="ignore")
    payload = parse_qs(raw)
    demo_case = (payload.get("demo_case") or [""])[0]

    demo_handlers = {
        "trigger_success": _run_trigger_success_demo,
        "trigger_failure": _run_trigger_failure_demo,
        "delete_success": _run_delete_success_demo,
        "delete_failure": _run_delete_failure_demo,
        "update_success": _run_update_success_demo,
        "update_failure": _run_update_failure_demo,
        "view_query": _run_view_query_demo,
    }
    handler = demo_handlers.get(demo_case)
    if handler is None:
        demo_result = {
            "status": "warning",
            "title": "未知演示项",
            "message": "没有找到对应的数据库演示逻辑。",
            "rows": [],
        }
    else:
        _cleanup_demo_content(db)
        demo_result = handler(db)
        _cleanup_demo_content(db)

    return templates.TemplateResponse(
        request,
        "database_demo.html",
        _database_demo_context(request=request, db=db, demo_result=demo_result),
    )


def _database_demo_context(
    *,
    request: Request,
    db: Session,
    demo_result: dict | None = None,
) -> dict:
    table_names = [
        "category",
        "organization",
        "learner",
        "user_account",
        "source_config",
        "article",
        "favorite_article",
        "ingest_run_log",
        "article_delete_history",
    ]
    table_counts = []
    for table_name in table_names:
        table_counts.append(_safe_table_count(db, table_name))

    object_status = {
        "trg_article_before_insert_validate": _database_object_exists(
            db,
            """
            SELECT COUNT(*)
            FROM information_schema.TRIGGERS
            WHERE TRIGGER_SCHEMA = DATABASE()
              AND TRIGGER_NAME = 'trg_article_before_insert_validate'
            """,
        ),
        "sp_delete_source_with_articles": _database_object_exists(
            db,
            """
            SELECT COUNT(*)
            FROM information_schema.ROUTINES
            WHERE ROUTINE_SCHEMA = DATABASE()
              AND ROUTINE_NAME = 'sp_delete_source_with_articles'
              AND ROUTINE_TYPE = 'PROCEDURE'
            """,
        ),
        "sp_update_article_with_source": _database_object_exists(
            db,
            """
            SELECT COUNT(*)
            FROM information_schema.ROUTINES
            WHERE ROUTINE_SCHEMA = DATABASE()
              AND ROUTINE_NAME = 'sp_update_article_with_source'
              AND ROUTINE_TYPE = 'PROCEDURE'
            """,
        ),
        "vw_article_overview": _database_object_exists(
            db,
            """
            SELECT COUNT(*)
            FROM information_schema.VIEWS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = 'vw_article_overview'
            """,
        ),
    }

    view_rows = []
    if object_status["vw_article_overview"]:
        try:
            view_rows = list(
                db.execute(
                    text(
                        """
                        SELECT article_id, title, category_name, org_name,
                               source_name, sync_status, favorite_count
                        FROM vw_article_overview
                        ORDER BY updated_at DESC
                        LIMIT 6
                        """
                    )
                )
                .mappings()
                .all()
            )
        except SQLAlchemyError:
            db.rollback()
            view_rows = []

    operations = [
        {
            "title": "含有事务应用的删除操作",
            "score": "13 分",
            "object_name": "sp_delete_source_with_articles",
            "object_type": "存储过程",
            "purpose": "删除一个数据源时，同时删除该数据源下的文章和对应收藏记录；任一步失败则整体回滚。",
            "tables": "source_config、article、favorite_article",
            "joins": "article.source_id = source_config.source_id；favorite_article.article_id = article.article_id",
            "condition": "source_config.source_id = ?",
            "sql": "CALL sp_delete_source_with_articles(数据源ID);",
            "demo": "运行 sql/004_advanced_ops_demo.sql 中 delete_success 和 delete_failure 两段。",
        },
        {
            "title": "触发器控制下的添加操作",
            "score": "20 分",
            "object_name": "trg_article_before_insert_validate",
            "object_type": "触发器",
            "purpose": "插入 article 前校验标题、发布日期、URL、分类、组织、来源是否合法。",
            "tables": "article、category、organization、source_config",
            "joins": "article.category_id = category.category_id；article.org_id = organization.org_id；article.source_id = source_config.source_id",
            "condition": "article.title 不为空；publish_date 不晚于当前日期；source_url 以 http:// 或 https:// 开头",
            "sql": "INSERT INTO article (...) VALUES (...);",
            "demo": "合法数据插入成功；空标题、未来日期或非法 URL 会被触发器拒绝。",
        },
        {
            "title": "存储过程控制下的更新操作",
            "score": "18 分",
            "object_name": "sp_update_article_with_source",
            "object_type": "存储过程",
            "purpose": "在一个事务中更新文章分类、组织、状态、备注，并同步更新关联数据源配置。",
            "tables": "article、category、organization、source_config",
            "joins": "article.source_id = source_config.source_id；article.category_id = category.category_id；article.org_id = organization.org_id",
            "condition": "article.article_id = ?；目标 category 和 organization 必须存在；采集间隔必须大于 0",
            "sql": "CALL sp_update_article_with_source(文章ID, 分类ID, 组织ID, 状态, 备注, 采集间隔, 解析器名);",
            "demo": "合法参数更新成功；不存在的分类或非法采集间隔会报错并回滚。",
        },
        {
            "title": "含有视图的查询操作",
            "score": "15 分",
            "object_name": "vw_article_overview",
            "object_type": "视图",
            "purpose": "把文章、分类、组织、来源、收藏数聚合成一个查询入口。",
            "tables": "article、category、organization、source_config、favorite_article",
            "joins": "article.category_id = category.category_id；article.org_id = organization.org_id；article.source_id = source_config.source_id；favorite_article.article_id = article.article_id",
            "condition": "基于视图按更新时间、来源类型、收藏数查询",
            "sql": "SELECT * FROM vw_article_overview ORDER BY updated_at DESC LIMIT 10;",
            "demo": "页面下方的视图预览即基于 vw_article_overview 查询。",
        },
    ]

    demo_actions = [
        {
            "case": "trigger_success",
            "title": "触发器添加成功",
            "description": "插入一条合法文章，触发器放行并写入 article。",
        },
        {
            "case": "trigger_failure",
            "title": "触发器添加失败",
            "description": "尝试插入空标题、未来日期、非法 URL 的文章，触发器拒绝。",
        },
        {
            "case": "delete_success",
            "title": "事务删除成功",
            "description": "创建数据源、文章、收藏，再调用存储过程整体删除。",
        },
        {
            "case": "delete_failure",
            "title": "事务删除失败",
            "description": "传入不存在的数据源 ID，存储过程报错并回滚。",
        },
        {
            "case": "update_success",
            "title": "存储过程更新成功",
            "description": "调用存储过程同时更新文章和关联数据源配置。",
        },
        {
            "case": "update_failure",
            "title": "存储过程更新失败",
            "description": "传入非法分类和采集间隔，验证更新失败后数据未被写坏。",
        },
        {
            "case": "view_query",
            "title": "视图查询",
            "description": "直接查询 vw_article_overview，展示多表关联后的结果。",
        },
    ]

    return {
        "request": request,
        "page_title": "Database Demo",
        "table_counts": table_counts,
        "object_status": object_status,
        "operations": operations,
        "view_rows": view_rows,
        "demo_actions": demo_actions,
        "demo_result": demo_result,
    }


@router.get("/pages/analysis", response_class=HTMLResponse)
def analysis_page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    article_repo = ArticleRepository(db)
    recent_articles = article_repo.list_recent_real(limit=20)
    analysis = _build_recent_analysis(recent_articles)
    return templates.TemplateResponse(
        request,
        "analysis.html",
        {
            "request": request,
            "page_title": "近期分析",
            "articles": recent_articles,
            "analysis": analysis,
        },
    )


@router.get("/pages/articles", response_class=HTMLResponse)
def articles_page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    article_repo = ArticleRepository(db)
    learner_repo = LearnerRepository(db)
    favorite_repo = FavoriteRepository(db)
    current_account = read_auth_cookie(request)

    learners = learner_repo.list_active(limit=200)
    selected_learner_id: int | None = None
    if current_account:
        selected_learner_id = int(current_account["learner_id"])

    favorite_article_ids: set[int] = set()
    if selected_learner_id is not None:
        favorite_article_ids = favorite_repo.list_article_ids_by_learner(selected_learner_id)

    keyword = (request.query_params.get("q") or "").strip()
    source_id = _parse_optional_int(request.query_params.get("source_id"))
    category_id = _parse_optional_int(request.query_params.get("category_id"))
    favorite_status = request.query_params.get("favorite_status") or "all"
    if favorite_status not in {"all", "favorited", "unfavorited"}:
        favorite_status = "all"
    sort = request.query_params.get("sort") or "updated_desc"
    if sort not in {"updated_desc", "publish_desc", "publish_asc", "title_asc"}:
        sort = "updated_desc"

    articles = article_repo.search_articles(
        keyword=keyword or None,
        source_id=source_id,
        category_id=category_id,
        favorite_status=favorite_status,
        learner_id=selected_learner_id,
        include_demo=False,
        sort=sort,
        limit=100,
    )
    result_count = article_repo.count_search_results(
        keyword=keyword or None,
        source_id=source_id,
        category_id=category_id,
        favorite_status=favorite_status,
        learner_id=selected_learner_id,
        include_demo=False,
    )
    visible_article_count = article_repo.count_search_results(include_demo=False)
    sources = list(
        db.execute(
            text(
                """
                SELECT source_id,
                       source_name,
                       COALESCE(NULLIF(source_display_name, ''), source_name) AS display_name
                FROM source_config
                WHERE source_url NOT LIKE 'https://demo.local/%'
                  AND source_url NOT LIKE 'ftp://demo.local/%'
                ORDER BY display_name ASC
                """
            )
        ).mappings()
    )
    categories = list(
        db.execute(
            text(
                """
                SELECT category_id, category_name
                FROM category
                WHERE status = 1
                ORDER BY sort_order ASC, category_name ASC
                """
            )
        ).mappings()
    )

    context = {
        "request": request,
        "page_title": "Articles",
        "articles": articles,
        "article_count": visible_article_count,
        "result_count": result_count,
        "learners": learners,
        "sources": sources,
        "categories": categories,
        "filters": {
            "q": keyword,
            "source_id": source_id,
            "category_id": category_id,
            "favorite_status": favorite_status,
            "sort": sort,
        },
        "return_url": str(request.url.path) + (f"?{request.url.query}" if request.url.query else ""),
        "selected_learner_id": selected_learner_id,
        "selected_username": current_account["username"] if current_account else None,
        "favorite_article_ids": favorite_article_ids,
        "delete_history": article_repo.list_delete_history(limit=12, include_demo=False),
        "msg": request.query_params.get("msg"),
    }
    return templates.TemplateResponse(request, "articles.html", context)


@router.get("/pages/sources", response_class=HTMLResponse)
def sources_page(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    source_repo = SourceRepository(db)
    context = {
        "request": request,
        "page_title": "Sources",
        "sources": source_repo.list_all(),
        "msg": request.query_params.get("msg"),
    }
    return templates.TemplateResponse(request, "sources.html", context)


@router.post("/pages/sources/create")
async def create_source(
    request: Request,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    current_account = read_auth_cookie(request)
    if current_account is None:
        return RedirectResponse(url="/login?msg=login_required&next=/pages/sources", status_code=303)
    if current_account.get("role") != "admin":
        return RedirectResponse(url="/pages/sources?msg=permission_denied", status_code=303)

    raw = (await request.body()).decode("utf-8", errors="ignore")
    payload = parse_qs(raw)

    source_name = (payload.get("source_name") or [""])[0].strip()
    source_display_name = (payload.get("source_display_name") or [""])[0].strip() or None
    source_url = (payload.get("source_url") or [""])[0].strip()
    source_type = (payload.get("source_type") or ["rss"])[0].strip() or "rss"
    parser_name = (payload.get("parser_name") or ["rss_default"])[0].strip() or "rss_default"
    remark = (payload.get("remark") or [""])[0].strip() or None
    is_enabled = 1 if (payload.get("is_enabled") or ["0"])[0] == "1" else 0

    try:
        fetch_interval_minutes = int((payload.get("fetch_interval_minutes") or ["60"])[0])
    except ValueError:
        fetch_interval_minutes = 60

    if not source_name or not source_url:
        return RedirectResponse(url="/pages/sources?msg=source_required", status_code=303)
    if not source_url.startswith(("http://", "https://")):
        return RedirectResponse(url="/pages/sources?msg=source_url_invalid", status_code=303)
    if fetch_interval_minutes <= 0:
        return RedirectResponse(url="/pages/sources?msg=source_interval_invalid", status_code=303)

    repo = SourceRepository(db)
    _, created = repo.create_source(
        source_name=source_name,
        source_display_name=source_display_name,
        source_url=source_url,
        source_type=source_type,
        is_enabled=is_enabled,
        fetch_interval_minutes=fetch_interval_minutes,
        parser_name=parser_name,
        remark=remark,
    )
    msg = "source_created" if created else "source_exists"
    return RedirectResponse(url=f"/pages/sources?msg={msg}", status_code=303)


@router.post("/pages/sources/toggle")
async def toggle_source(
    request: Request,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    current_account = read_auth_cookie(request)
    if current_account is None:
        return RedirectResponse(url="/login?msg=login_required&next=/pages/sources", status_code=303)
    if current_account.get("role") != "admin":
        return RedirectResponse(url="/pages/sources?msg=permission_denied", status_code=303)

    raw = (await request.body()).decode("utf-8", errors="ignore")
    payload = parse_qs(raw)

    try:
        source_id = int((payload.get("source_id") or ["0"])[0])
    except ValueError:
        source_id = 0
    action = (payload.get("action") or ["enable"])[0]

    repo = SourceRepository(db)
    updated = repo.set_enabled(source_id=source_id, is_enabled=1 if action == "enable" else 0)
    if not updated:
        msg = "source_missing"
    else:
        msg = "source_enabled" if action == "enable" else "source_disabled"
    return RedirectResponse(url=f"/pages/sources?msg={msg}", status_code=303)


@router.post("/pages/articles/favorite")
async def toggle_favorite(
    request: Request,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    current_account = read_auth_cookie(request)
    if current_account is None:
        return RedirectResponse(url="/login?msg=login_required&next=/pages/articles", status_code=303)

    raw = (await request.body()).decode("utf-8", errors="ignore")
    payload = parse_qs(raw)

    learner_id = int(current_account["learner_id"])
    article_id = int((payload.get("article_id") or ["0"])[0])
    action = (payload.get("action") or ["add"])[0]
    return_url = _safe_next_url((payload.get("return_url") or ["/pages/articles"])[0])

    repo = FavoriteRepository(db)
    if action == "remove":
        removed = repo.remove_favorite(learner_id=learner_id, article_id=article_id)
        msg = "favorite_removed" if removed else "favorite_missing"
    else:
        _, created = repo.create_favorite(learner_id=learner_id, article_id=article_id)
        msg = "favorite_created" if created else "favorite_exists"

    return RedirectResponse(url=_append_msg(return_url, msg), status_code=303)


@router.post("/pages/articles/delete")
async def delete_article(
    request: Request,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    current_account = read_auth_cookie(request)
    if current_account is None:
        return RedirectResponse(url="/login?msg=login_required&next=/pages/articles", status_code=303)
    if current_account.get("role") != "admin":
        return RedirectResponse(url="/pages/articles?msg=permission_denied", status_code=303)

    raw = (await request.body()).decode("utf-8", errors="ignore")
    payload = parse_qs(raw)

    learner_id = int(current_account["learner_id"])
    article_id = int((payload.get("article_id") or ["0"])[0])
    delete_reason = (payload.get("delete_reason") or ["页面手动删除"])[0]
    return_url = _safe_next_url((payload.get("return_url") or ["/pages/articles"])[0])

    repo = ArticleRepository(db)
    deleted = repo.delete_with_history(
        article_id=article_id,
        deleted_by_learner_id=learner_id or None,
        delete_reason=delete_reason,
    )
    msg = "article_deleted" if deleted else "article_missing"
    return RedirectResponse(url=_append_msg(return_url, msg), status_code=303)


@router.post("/pages/ingest/run-once", response_class=HTMLResponse)
def ingest_page(request: Request, db: Session = Depends(get_db)) -> Response:
    current_account = read_auth_cookie(request)
    if current_account is None:
        return RedirectResponse(url="/login?msg=login_required&next=/pages/articles", status_code=303)
    if current_account.get("role") != "admin":
        return RedirectResponse(url="/pages/articles?msg=permission_denied", status_code=303)

    results = IngestService(db).run_once()
    return templates.TemplateResponse(
        request,
        "ingest_result.html",
        {
            "request": request,
            "page_title": "Ingest Result",
            "results": results,
        },
    )


def _ensure_advanced_demo_base_data(db: Session) -> dict[str, int]:
    db.execute(
        text(
            """
            INSERT IGNORE INTO category (category_name, description, sort_order, status)
            VALUES
                ('advanced_news', 'demo category for advanced SQL operations', 10, 1),
                ('advanced_policy', 'target category for update procedure demo', 11, 1)
            """
        )
    )
    db.execute(
        text(
            """
            INSERT IGNORE INTO organization (org_name, org_type, contact_person, phone, remark)
            VALUES
                ('advanced_org', 'demo', 'advanced_admin', '13800000002', 'demo organization for advanced SQL operations'),
                ('advanced_org_target', 'demo', 'advanced_admin', '13800000003', 'target organization for update procedure demo')
            """
        )
    )
    db.execute(
        text(
            """
            INSERT INTO learner (learner_name, gender, department, party_branch, phone, status)
            SELECT 'advanced_user', 'M', 'database', 'demo_branch', '13800000004', 1
            WHERE NOT EXISTS (
                SELECT 1 FROM learner WHERE learner_name = 'advanced_user'
            )
            """
        )
    )
    db.commit()

    values = db.execute(
        text(
            """
            SELECT
                (SELECT category_id FROM category WHERE category_name = 'advanced_news') AS cat_news,
                (SELECT category_id FROM category WHERE category_name = 'advanced_policy') AS cat_policy,
                (SELECT org_id FROM organization WHERE org_name = 'advanced_org') AS org_demo,
                (SELECT org_id FROM organization WHERE org_name = 'advanced_org_target') AS org_target,
                (SELECT learner_id FROM learner WHERE learner_name = 'advanced_user' ORDER BY learner_id LIMIT 1) AS learner_demo
            """
        )
    ).mappings().one()
    return {key: int(value) for key, value in values.items()}


def _demo_suffix() -> str:
    return datetime.now().strftime("%Y%m%d%H%M%S%f")


def _create_demo_source(db: Session, *, prefix: str, remark: str) -> int:
    suffix = _demo_suffix()
    source_name = f"{prefix}_{suffix}"
    source_url = f"https://demo.local/{prefix}-{suffix}"
    db.execute(
        text(
            """
            INSERT INTO source_config
                (source_name, source_url, source_type, is_enabled, fetch_interval_minutes, parser_name, remark)
            VALUES
                (:source_name, :source_url, 'rss', 1, 60, 'rss_default', :remark)
            """
        ),
        {
            "source_name": source_name,
            "source_url": source_url,
            "remark": remark,
        },
    )
    return int(
        db.execute(
            text("SELECT source_id FROM source_config WHERE source_name = :source_name"),
            {"source_name": source_name},
        ).scalar_one()
    )


def _create_demo_article(
    db: Session,
    *,
    title: str,
    source_url: str,
    source_id: int,
    category_id: int,
    org_id: int,
    sync_status: str = "synced",
) -> int:
    db.execute(
        text(
            """
            INSERT INTO article
                (title, publish_date, summary, content, source_url, source_id, category_id, org_id,
                 sync_status, is_manual, is_key_article, study_count, click_count)
            VALUES
                (:title, :publish_date, :summary, :content, :source_url, :source_id, :category_id, :org_id,
                 :sync_status, 0, 0, 0, 0)
            """
        ),
        {
            "title": title,
            "publish_date": date.today(),
            "summary": "database demo summary",
            "content": "database demo content",
            "source_url": source_url,
            "source_id": source_id,
            "category_id": category_id,
            "org_id": org_id,
            "sync_status": sync_status,
        },
    )
    return int(
        db.execute(
            text("SELECT article_id FROM article WHERE source_url = :source_url"),
            {"source_url": source_url},
        ).scalar_one()
    )


def _source_related_counts(db: Session, *, source_id: int, article_id: int | None = None) -> dict[str, int]:
    favorite_sql = "SELECT COUNT(*) FROM favorite_article WHERE article_id = :article_id"
    favorite_count = 0
    if article_id is not None:
        favorite_count = int(db.execute(text(favorite_sql), {"article_id": article_id}).scalar() or 0)
    return {
        "source_count": int(
            db.execute(text("SELECT COUNT(*) FROM source_config WHERE source_id = :source_id"), {"source_id": source_id}).scalar()
            or 0
        ),
        "article_count": int(
            db.execute(text("SELECT COUNT(*) FROM article WHERE source_id = :source_id"), {"source_id": source_id}).scalar()
            or 0
        ),
        "favorite_count": favorite_count,
    }


def _run_trigger_success_demo(db: Session) -> dict:
    if not _object_status(db, "trigger", "trg_article_before_insert_validate"):
        return _demo_warning("触发器添加成功演示", "触发器尚未创建，请先在 Workbench 执行 sql/003_advanced_ops.sql。")

    ids = _ensure_advanced_demo_base_data(db)
    suffix = _demo_suffix()
    source_id = _create_demo_source(db, prefix="page_trigger_success_source", remark="page trigger success demo")
    source_url = f"https://demo.local/page-trigger-success-{suffix}"
    try:
        article_id = _create_demo_article(
            db,
            title="页面演示：触发器允许的合法文章",
            source_url=source_url,
            source_id=source_id,
            category_id=ids["cat_news"],
            org_id=ids["org_demo"],
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        return _demo_error("触发器添加成功演示", "合法数据插入失败，请检查触发器或基础表数据。", exc)

    row = db.execute(
        text(
            """
            SELECT article_id, title, publish_date, source_url
            FROM article
            WHERE article_id = :article_id
            """
        ),
        {"article_id": article_id},
    ).mappings().one()
    return {
        "status": "ok",
        "title": "触发器添加成功演示",
        "message": "合法文章通过 BEFORE INSERT 触发器校验，并成功写入 article 表。",
        "sql": "INSERT INTO article (...) VALUES (...合法标题、当前日期、https URL...);",
        "rows": [dict(row)],
    }


def _run_trigger_failure_demo(db: Session) -> dict:
    if not _object_status(db, "trigger", "trg_article_before_insert_validate"):
        return _demo_warning("触发器添加失败演示", "触发器尚未创建，请先在 Workbench 执行 sql/003_advanced_ops.sql。")

    ids = _ensure_advanced_demo_base_data(db)
    suffix = _demo_suffix()
    source_id = _create_demo_source(db, prefix="page_trigger_failure_source", remark="page trigger failure demo")
    db.commit()
    invalid_url = f"ftp://demo.local/page-trigger-failure-{suffix}"
    try:
        db.execute(
            text(
                """
                INSERT INTO article
                    (title, publish_date, summary, content, source_url, source_id, category_id, org_id,
                     sync_status, is_manual, is_key_article, study_count, click_count)
                VALUES
                    ('', :publish_date, 'invalid summary', 'invalid content', :source_url, :source_id, :category_id, :org_id,
                     'synced', 0, 0, 0, 0)
                """
            ),
            {
                "publish_date": date.today() + timedelta(days=1),
                "source_url": invalid_url,
                "source_id": source_id,
                "category_id": ids["cat_news"],
                "org_id": ids["org_demo"],
            },
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        invalid_count = int(
            db.execute(
                text("SELECT COUNT(*) FROM article WHERE source_url = :source_url"),
                {"source_url": invalid_url},
            ).scalar()
            or 0
        )
        return {
            "status": "ok",
            "title": "触发器添加失败演示",
            "message": "非法文章被触发器拒绝，article 表中没有产生脏数据。",
            "sql": "INSERT INTO article (title='', publish_date=明天, source_url='ftp://...')",
            "rows": [
                {
                    "expected_result": "失败并回滚",
                    "actual_error": _short_db_error(exc),
                    "invalid_row_count": invalid_count,
                }
            ],
        }

    db.execute(text("DELETE FROM article WHERE source_url = :source_url"), {"source_url": invalid_url})
    db.commit()
    return _demo_warning("触发器添加失败演示", "非法文章竟然插入成功，说明触发器没有生效或未正确创建。")


def _run_delete_success_demo(db: Session) -> dict:
    if not _object_status(db, "procedure", "sp_delete_source_with_articles"):
        return _demo_warning("事务删除成功演示", "删除存储过程尚未创建，请先在 Workbench 执行 sql/003_advanced_ops.sql。")

    ids = _ensure_advanced_demo_base_data(db)
    suffix = _demo_suffix()
    source_id = _create_demo_source(db, prefix="page_delete_success_source", remark="page delete success demo")
    article_id = _create_demo_article(
        db,
        title="页面演示：事务删除成功文章",
        source_url=f"https://demo.local/page-delete-success-{suffix}",
        source_id=source_id,
        category_id=ids["cat_news"],
        org_id=ids["org_demo"],
    )
    db.execute(
        text("INSERT INTO favorite_article (learner_id, article_id) VALUES (:learner_id, :article_id)"),
        {"learner_id": ids["learner_demo"], "article_id": article_id},
    )
    db.commit()

    before = _source_related_counts(db, source_id=source_id, article_id=article_id)
    try:
        db.execute(text("CALL sp_delete_source_with_articles(:source_id)"), {"source_id": source_id})
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        return _demo_error("事务删除成功演示", "调用删除存储过程失败。", exc)

    after = _source_related_counts(db, source_id=source_id, article_id=article_id)
    return {
        "status": "ok",
        "title": "事务删除成功演示",
        "message": "存储过程在一个事务中删除 source_config、article 和 favorite_article，三类记录全部清零。",
        "sql": "CALL sp_delete_source_with_articles(数据源ID);",
        "rows": [
            {"stage": "删除前", **before},
            {"stage": "删除后", **after},
        ],
    }


def _run_delete_failure_demo(db: Session) -> dict:
    if not _object_status(db, "procedure", "sp_delete_source_with_articles"):
        return _demo_warning("事务删除失败演示", "删除存储过程尚未创建，请先在 Workbench 执行 sql/003_advanced_ops.sql。")

    missing_source_id = 999999999999
    try:
        db.execute(text("CALL sp_delete_source_with_articles(:source_id)"), {"source_id": missing_source_id})
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        return {
            "status": "ok",
            "title": "事务删除失败演示",
            "message": "传入不存在的数据源 ID，存储过程主动报错；由于有事务处理，数据库不会产生半删除状态。",
            "sql": "CALL sp_delete_source_with_articles(不存在的数据源ID);",
            "rows": [
                {
                    "expected_result": "失败并回滚",
                    "source_id": missing_source_id,
                    "actual_error": _short_db_error(exc),
                }
            ],
        }
    return _demo_warning("事务删除失败演示", "不存在的数据源 ID 没有触发失败，说明存储过程校验逻辑需要检查。")


def _run_update_success_demo(db: Session) -> dict:
    if not _object_status(db, "procedure", "sp_update_article_with_source"):
        return _demo_warning("存储过程更新成功演示", "更新存储过程尚未创建，请先在 Workbench 执行 sql/003_advanced_ops.sql。")

    ids = _ensure_advanced_demo_base_data(db)
    suffix = _demo_suffix()
    source_id = _create_demo_source(db, prefix="page_update_success_source", remark="page update success demo")
    article_id = _create_demo_article(
        db,
        title="页面演示：存储过程更新成功文章",
        source_url=f"https://demo.local/page-update-success-{suffix}",
        source_id=source_id,
        category_id=ids["cat_news"],
        org_id=ids["org_demo"],
    )
    db.commit()

    before = _article_source_state(db, article_id)
    try:
        db.execute(
            text(
                """
                CALL sp_update_article_with_source(
                    :article_id, :category_id, :org_id, :sync_status,
                    :editor_note, :fetch_interval_minutes, :parser_name
                )
                """
            ),
            {
                "article_id": article_id,
                "category_id": ids["cat_policy"],
                "org_id": ids["org_target"],
                "sync_status": "reviewed",
                "editor_note": "页面演示：存储过程成功更新",
                "fetch_interval_minutes": 120,
                "parser_name": "rss_reviewed",
            },
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        return _demo_error("存储过程更新成功演示", "调用更新存储过程失败。", exc)

    after = _article_source_state(db, article_id)
    return {
        "status": "ok",
        "title": "存储过程更新成功演示",
        "message": "存储过程在事务中同时更新 article 和 source_config，下面展示更新前后对比。",
        "sql": "CALL sp_update_article_with_source(文章ID, 新分类ID, 新组织ID, 状态, 备注, 采集间隔, 解析器名);",
        "rows": [
            {"stage": "更新前", **before},
            {"stage": "更新后", **after},
        ],
    }


def _run_update_failure_demo(db: Session) -> dict:
    if not _object_status(db, "procedure", "sp_update_article_with_source"):
        return _demo_warning("存储过程更新失败演示", "更新存储过程尚未创建，请先在 Workbench 执行 sql/003_advanced_ops.sql。")

    ids = _ensure_advanced_demo_base_data(db)
    suffix = _demo_suffix()
    source_id = _create_demo_source(db, prefix="page_update_failure_source", remark="page update failure demo")
    article_id = _create_demo_article(
        db,
        title="页面演示：存储过程更新失败文章",
        source_url=f"https://demo.local/page-update-failure-{suffix}",
        source_id=source_id,
        category_id=ids["cat_news"],
        org_id=ids["org_demo"],
    )
    db.commit()

    before = _article_source_state(db, article_id)
    try:
        db.execute(
            text(
                """
                CALL sp_update_article_with_source(
                    :article_id, 999999999, :org_id, 'bad_status',
                    '这段备注不应该被保存', -1, 'bad_parser'
                )
                """
            ),
            {
                "article_id": article_id,
                "org_id": ids["org_demo"],
            },
        )
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        after = _article_source_state(db, article_id)
        return {
            "status": "ok",
            "title": "存储过程更新失败演示",
            "message": "非法分类和非法采集间隔触发存储过程报错，事务回滚后数据保持原状。",
            "sql": "CALL sp_update_article_with_source(文章ID, 不存在的分类ID, ..., 采集间隔=-1, ...);",
            "rows": [
                {"stage": "失败前", **before},
                {"stage": "失败后", **after},
                {"stage": "错误信息", "actual_error": _short_db_error(exc)},
            ],
        }
    return _demo_warning("存储过程更新失败演示", "非法参数竟然更新成功，说明存储过程校验逻辑需要检查。")


def _run_view_query_demo(db: Session) -> dict:
    if not _object_status(db, "view", "vw_article_overview"):
        return _demo_warning("视图查询演示", "视图尚未创建，请先在 Workbench 执行 sql/003_advanced_ops.sql。")

    rows = list(
        db.execute(
            text(
                """
                SELECT article_id, title, category_name, org_name,
                       source_name, sync_status, favorite_count
                FROM vw_article_overview
                ORDER BY updated_at DESC
                LIMIT 8
                """
            )
        )
        .mappings()
        .all()
    )
    return {
        "status": "ok",
        "title": "视图查询演示",
        "message": "查询结果来自 vw_article_overview，这个视图已经把 article、category、organization、source_config、favorite_article 做了多表关联。",
        "sql": "SELECT article_id, title, category_name, org_name, source_name, sync_status, favorite_count FROM vw_article_overview ORDER BY updated_at DESC LIMIT 8;",
        "rows": [dict(row) for row in rows],
    }


def _article_source_state(db: Session, article_id: int) -> dict:
    row = db.execute(
        text(
            """
            SELECT a.article_id, a.category_id, a.org_id, a.sync_status, a.editor_note,
                   s.fetch_interval_minutes, s.parser_name
            FROM article AS a
            INNER JOIN source_config AS s ON s.source_id = a.source_id
            WHERE a.article_id = :article_id
            """
        ),
        {"article_id": article_id},
    ).mappings().one()
    return dict(row)


def _object_status(db: Session, object_type: str, object_name: str) -> bool:
    if object_type == "trigger":
        return _database_object_exists(
            db,
            """
            SELECT COUNT(*)
            FROM information_schema.TRIGGERS
            WHERE TRIGGER_SCHEMA = DATABASE()
              AND TRIGGER_NAME = 'trg_article_before_insert_validate'
            """,
        )
    if object_type == "view":
        return _database_object_exists(
            db,
            """
            SELECT COUNT(*)
            FROM information_schema.VIEWS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = 'vw_article_overview'
            """,
        )
    return _database_object_exists(
        db,
        """
        SELECT COUNT(*)
        FROM information_schema.ROUTINES
        WHERE ROUTINE_SCHEMA = DATABASE()
          AND ROUTINE_NAME = :object_name
          AND ROUTINE_TYPE = 'PROCEDURE'
        """.replace(":object_name", f"'{object_name}'"),
    )


def _safe_table_count(db: Session, table_name: str) -> dict:
    try:
        count = int(db.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar() or 0)
    except SQLAlchemyError:
        db.rollback()
        return {"name": table_name, "count": "-", "exists": False}
    return {"name": table_name, "count": count, "exists": True}


def _cleanup_demo_content(db: Session) -> None:
    """Keep database-demo rows from mixing into real article content."""
    demo_url_filter = "(source_url LIKE 'https://demo.local/%' OR source_url LIKE 'ftp://demo.local/%')"
    try:
        db.execute(
            text(
                f"""
                DELETE fa
                FROM favorite_article AS fa
                INNER JOIN article AS a ON a.article_id = fa.article_id
                WHERE {demo_url_filter.replace("source_url", "a.source_url")}
                """
            )
        )
        db.execute(text(f"DELETE FROM article WHERE {demo_url_filter}"))
        db.execute(text(f"DELETE FROM article_delete_history WHERE {demo_url_filter}"))
        db.execute(
            text(
                f"""
                DELETE FROM source_config
                WHERE {demo_url_filter}
                   OR source_name LIKE 'advanced_%'
                   OR source_name LIKE 'page_%'
                """
            )
        )
        db.commit()
    except SQLAlchemyError:
        db.rollback()


def _build_recent_analysis(articles: list[Article]) -> dict:
    source_counter: Counter[str] = Counter()
    category_counter: Counter[str] = Counter()
    theme_counter: Counter[str] = Counter()
    publish_dates = []

    theme_keywords = {
        "时政要闻": ["习近平", "中央", "国务院", "会议", "政治局", "调研", "部署"],
        "经济发展": ["经济", "发展", "增长", "产业", "市场", "消费", "投资", "企业"],
        "民生保障": ["民生", "就业", "教育", "医疗", "养老", "住房", "保障"],
        "乡村振兴": ["乡村", "农业", "农村", "粮食", "夏粮", "丰收"],
        "生态文明": ["生态", "绿色", "环境", "污染", "低碳", "碳"],
        "科技创新": ["科技", "创新", "数字", "智能", "人工智能", "数据"],
        "国际交流": ["国际", "全球", "外交", "合作", "China", "world", "foreign"],
    }

    for article in articles:
        if article.source:
            source_name = article.source.source_display_name or article.source.source_name
        else:
            source_name = "手动/未知来源"
        category_name = article.category.category_name if article.category else "未分类"

        source_counter[source_name] += 1
        category_counter[category_name] += 1
        if article.publish_date:
            publish_dates.append(article.publish_date)

        text_body = " ".join(
            [
                article.title or "",
                article.summary or "",
                article.keyword_text or "",
                article.content or "",
            ]
        ).lower()
        for theme, keywords in theme_keywords.items():
            score = sum(text_body.count(keyword.lower()) for keyword in keywords)
            if score > 0:
                theme_counter[theme] += score

    total = len(articles)
    if total > 0 and not theme_counter:
        theme_counter["综合资讯"] = total

    top_themes = _counter_rows(theme_counter, denominator=max(sum(theme_counter.values()), 1))
    source_rows = _counter_rows(source_counter, denominator=max(total, 1))
    category_rows = _counter_rows(category_counter, denominator=max(total, 1))

    date_range = "暂无发布时间"
    if publish_dates:
        date_range = f"{min(publish_dates)} 至 {max(publish_dates)}"

    if total == 0:
        summary = "当前数据库中还没有可分析的真实文章。请先运行一次采集，或在数据源管理中添加可用 RSS 来源。"
    else:
        main_themes = "、".join(row["name"] for row in top_themes[:3]) or "综合资讯"
        main_sources = "、".join(row["name"] for row in source_rows[:2]) or "未知来源"
        summary = (
            f"最近获取的 {total} 篇真实文章主要集中在 {main_themes} 等方向，"
            f"文章来源以 {main_sources} 为主，发布时间范围为 {date_range}。"
        )

    return {
        "total": total,
        "date_range": date_range,
        "latest_update": articles[0].updated_at if articles else None,
        "summary": summary,
        "top_themes": top_themes,
        "source_rows": source_rows,
        "category_rows": category_rows,
        "recommendations": [row["name"] for row in top_themes[:3]],
    }


def _counter_rows(counter: Counter[str], *, denominator: int) -> list[dict]:
    return [
        {
            "name": name,
            "count": count,
            "percent": round(count * 100 / denominator, 1),
        }
        for name, count in counter.most_common()
    ]


def _demo_warning(title: str, message: str) -> dict:
    return {"status": "warning", "title": title, "message": message, "rows": []}


def _demo_error(title: str, message: str, exc: SQLAlchemyError) -> dict:
    return {
        "status": "error",
        "title": title,
        "message": message,
        "rows": [{"actual_error": _short_db_error(exc)}],
    }


def _short_db_error(exc: SQLAlchemyError) -> str:
    return str(getattr(exc, "orig", exc))[:240]


def _database_object_exists(db: Session, sql: str) -> bool:
    try:
        return bool(db.execute(text(sql)).scalar() or 0)
    except SQLAlchemyError:
        db.rollback()
        return False


def _safe_next_url(value: str) -> str:
    if not value.startswith("/") or value.startswith("//"):
        return "/"
    return value


def _parse_optional_int(value: str | None) -> int | None:
    if not value:
        return None
    try:
        parsed = int(value)
    except ValueError:
        return None
    return parsed if parsed > 0 else None


def _append_msg(url: str, msg: str) -> str:
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}msg={quote(msg)}"
