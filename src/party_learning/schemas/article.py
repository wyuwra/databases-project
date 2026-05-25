from datetime import date, datetime

from pydantic import BaseModel, HttpUrl


class ArticleOut(BaseModel):
    article_id: int
    title: str
    publish_date: date
    source_url: HttpUrl | None = None
    category_id: int
    org_id: int
    source_id: int | None = None
    updated_at: datetime

    model_config = {"from_attributes": True}


class IngestResult(BaseModel):
    source_id: int
    source_name: str
    fetched_count: int
    inserted_count: int
    updated_count: int
    skipped_existing_count: int = 0
    failed_count: int
