from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse

from party_learning.api.router import api_router
from party_learning.core.auth import read_auth_cookie
from party_learning.core.config import get_settings
from party_learning.db.base import Base
from party_learning.db.schema_sync import ensure_default_user_accounts, ensure_source_config_columns
from party_learning.db.session import engine
from party_learning import models  # noqa: F401

settings = get_settings()

app = FastAPI(title=settings.app_name)
app.include_router(api_router)


@app.middleware("http")
async def require_login_for_system_pages(request: Request, call_next):
    path = request.url.path
    public_paths = {
        "/login",
        "/health",
        "/favicon.ico",
    }
    public_prefixes = (
        "/docs",
        "/openapi.json",
        "/redoc",
    )

    is_public = path in public_paths or any(path.startswith(prefix) for prefix in public_prefixes)
    if is_public or read_auth_cookie(request) is not None:
        return await call_next(request)

    next_url = path
    if request.url.query:
        next_url = f"{next_url}?{request.url.query}"
    return RedirectResponse(
        url=f"/login?msg=login_required&next={quote(next_url)}",
        status_code=303,
    )


@app.on_event("startup")
def on_startup() -> None:
    # For course projects this is a quick bootstrap; production should use migrations.
    Base.metadata.create_all(bind=engine)
    ensure_source_config_columns(engine)
    ensure_default_user_accounts(engine)
