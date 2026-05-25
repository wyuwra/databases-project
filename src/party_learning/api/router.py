from fastapi import APIRouter

from party_learning.api.routes.articles import router as article_router
from party_learning.api.routes.health import router as health_router
from party_learning.api.routes.pages import router as page_router

api_router = APIRouter()
api_router.include_router(page_router)
api_router.include_router(health_router)
api_router.include_router(article_router)
