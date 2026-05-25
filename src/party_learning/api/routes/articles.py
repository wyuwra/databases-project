from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from party_learning.db.session import get_db
from party_learning.repositories.article_repository import ArticleRepository
from party_learning.schemas.article import ArticleOut, IngestResult
from party_learning.services.ingest_service import IngestService

router = APIRouter(prefix="/articles", tags=["articles"])


@router.get("", response_model=list[ArticleOut])
def list_articles(
    limit: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[ArticleOut]:
    repo = ArticleRepository(db)
    return [ArticleOut.model_validate(x) for x in repo.list_recent(limit=limit)]


@router.post("/ingest/run-once", response_model=list[IngestResult])
def run_ingest_once(db: Session = Depends(get_db)) -> list[IngestResult]:
    return IngestService(db).run_once()

