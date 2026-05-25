from dataclasses import dataclass
from datetime import date

from party_learning.models.source_config import SourceConfig


@dataclass(slots=True)
class RawArticle:
    title: str
    publish_date: date
    category_id: int
    org_id: int
    source_url: str | None = None
    author_name: str | None = None
    keyword_text: str | None = None
    summary: str | None = None
    content: str | None = None


class BaseCrawler:
    """Crawler interface. Different source types implement their own fetch logic."""

    source_type = "base"

    def fetch(self, source: SourceConfig) -> list[RawArticle]:
        raise NotImplementedError

