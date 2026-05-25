from datetime import datetime

from sqlalchemy.orm import Session

from party_learning.crawlers.base import RawArticle
from party_learning.crawlers.registry import get_crawler
from party_learning.models.ingest_run_log import IngestRunLog
from party_learning.repositories.article_repository import ArticleRepository
from party_learning.repositories.source_repository import SourceRepository
from party_learning.schemas.article import IngestResult


class IngestService:
    # User requirement: per run total limit across all sources.
    TOTAL_ITEMS_PER_RUN = 5

    def __init__(self, db: Session) -> None:
        self.db = db
        self.article_repo = ArticleRepository(db)
        self.source_repo = SourceRepository(db)

    def run_once(self) -> list[IngestResult]:
        results: list[IngestResult] = []
        sources = self.source_repo.list_enabled()

        fetched_map: dict[int, list[RawArticle]] = {}
        failed_map: dict[int, int] = {}
        skipped_existing_map: dict[int, int] = {}

        # 1) Fetch from every enabled source first.
        for source in sources:
            try:
                crawler = get_crawler(source.source_type)
                fetched_map[source.source_id] = crawler.fetch(source)
                failed_map[source.source_id] = 0
            except Exception:
                fetched_map[source.source_id] = []
                failed_map[source.source_id] = 1

        # 2) Prefer articles that are not already stored, otherwise RSS front pages
        # repeatedly upsert the same first rows and the run appears to do nothing.
        candidate_urls = [
            item.source_url
            for rows in fetched_map.values()
            for item in rows
            if item.source_url
        ]
        existing_urls = self.article_repo.list_existing_source_urls(candidate_urls)
        seen_urls: set[str] = set()
        new_map: dict[int, list[RawArticle]] = {}

        for source in sources:
            source_new_rows: list[RawArticle] = []
            skipped_existing = 0
            for item in fetched_map.get(source.source_id, []):
                if item.source_url and (
                    item.source_url in existing_urls or item.source_url in seen_urls
                ):
                    skipped_existing += 1
                    continue
                if item.source_url:
                    seen_urls.add(item.source_url)
                source_new_rows.append(item)
            new_map[source.source_id] = source_new_rows
            skipped_existing_map[source.source_id] = skipped_existing

        # 3) Distribute total quota across all sources (round-robin).
        selected_map: dict[int, list[RawArticle]] = {s.source_id: [] for s in sources}
        remaining = self.TOTAL_ITEMS_PER_RUN
        while remaining > 0:
            moved = False
            for source in sources:
                if remaining <= 0:
                    break
                bucket = new_map.get(source.source_id, [])
                if bucket:
                    selected_map[source.source_id].append(bucket.pop(0))
                    remaining -= 1
                    moved = True
            if not moved:
                break

        # 4) Upsert only selected rows.
        for source in sources:
            fetched_rows = selected_map.get(source.source_id, [])
            inserted_count = 0
            updated_count = 0
            failed_count = failed_map.get(source.source_id, 0)

            try:
                rows = [
                    {
                        "title": item.title,
                        "publish_date": item.publish_date,
                        "category_id": item.category_id,
                        "org_id": item.org_id,
                        "source_id": source.source_id,
                        "source_url": item.source_url,
                        "author_name": item.author_name,
                        "keyword_text": item.keyword_text,
                        "summary": item.summary,
                        "content": item.content,
                    }
                    for item in fetched_rows
                ]
                if rows:
                    inserted_count, updated_count = self.article_repo.upsert_many(rows)
                    self.db.commit()
            except Exception:
                self.db.rollback()
                failed_count += len(fetched_rows) or 1

            results.append(
                IngestResult(
                    source_id=source.source_id,
                    source_name=source.source_display_name or source.source_name,
                    fetched_count=len(fetched_rows),
                    inserted_count=inserted_count,
                    updated_count=updated_count,
                    skipped_existing_count=skipped_existing_map.get(source.source_id, 0),
                    failed_count=failed_count,
                )
            )
        self._record_run_log(results)
        return results

    def _record_run_log(self, results: list[IngestResult]) -> None:
        log = IngestRunLog(
            finished_at=datetime.now(),
            total_fetched_count=sum(x.fetched_count for x in results),
            total_inserted_count=sum(x.inserted_count for x in results),
            total_updated_count=sum(x.updated_count for x in results),
            total_skipped_existing_count=sum(x.skipped_existing_count for x in results),
            total_failed_count=sum(x.failed_count for x in results),
            status="failed" if any(x.failed_count for x in results) else "success",
            message="ingest run completed",
        )
        self.db.add(log)
        self.db.commit()
