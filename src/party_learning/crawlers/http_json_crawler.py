from datetime import date

import requests

from party_learning.core.config import get_settings
from party_learning.crawlers.base import BaseCrawler, RawArticle
from party_learning.models.source_config import SourceConfig


class HttpJsonCrawler(BaseCrawler):
    """
    Expects source URL to return JSON list with keys:
    title, publish_date(YYYY-MM-DD), category_id, org_id, source_url, author_name, keyword_text, summary, content
    """

    source_type = "http_json"

    def fetch(self, source: SourceConfig) -> list[RawArticle]:
        settings = get_settings()
        resp = requests.get(source.source_url, timeout=settings.request_timeout_seconds)
        resp.raise_for_status()
        data = resp.json()

        if not isinstance(data, list):
            return []

        rows: list[RawArticle] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            if not title:
                continue
            publish_date_raw = str(item.get("publish_date", date.today().isoformat()))
            rows.append(
                RawArticle(
                    title=title,
                    publish_date=date.fromisoformat(publish_date_raw),
                    category_id=int(item.get("category_id", 1)),
                    org_id=int(item.get("org_id", 1)),
                    source_url=item.get("source_url"),
                    author_name=item.get("author_name"),
                    keyword_text=item.get("keyword_text"),
                    summary=item.get("summary"),
                    content=item.get("content"),
                )
            )
        return rows

