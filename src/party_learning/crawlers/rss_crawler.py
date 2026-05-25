from datetime import date
from email.utils import parsedate_to_datetime
from xml.etree import ElementTree as ET

import requests

from party_learning.core.config import get_settings
from party_learning.crawlers.base import BaseCrawler, RawArticle
from party_learning.models.source_config import SourceConfig


class RssCrawler(BaseCrawler):
    source_type = "rss"

    def fetch(self, source: SourceConfig) -> list[RawArticle]:
        settings = get_settings()
        resp = requests.get(source.source_url, timeout=settings.request_timeout_seconds)
        resp.raise_for_status()

        root = ET.fromstring(resp.content)
        items = root.findall(".//item")
        rows: list[RawArticle] = []

        for item in items[:30]:
            title = (item.findtext("title") or "").strip()
            if not title:
                continue

            source_url = (item.findtext("link") or "").strip() or source.source_url
            summary = (item.findtext("description") or "").strip() or None
            publish_date = _parse_pub_date(item.findtext("pubDate"))

            rows.append(
                RawArticle(
                    title=title,
                    publish_date=publish_date,
                    category_id=1,
                    org_id=1,
                    source_url=source_url,
                    summary=summary,
                    content=summary,
                )
            )
        return rows


def _parse_pub_date(value: str | None) -> date:
    if not value:
        return date.today()
    try:
        return parsedate_to_datetime(value).date()
    except Exception:
        return date.today()

