from datetime import date

from party_learning.crawlers.base import BaseCrawler, RawArticle
from party_learning.models.source_config import SourceConfig


class MockCrawler(BaseCrawler):
    source_type = "mock"

    def fetch(self, source: SourceConfig) -> list[RawArticle]:
        return [
            RawArticle(
                title=f"{source.source_name}-示例文章",
                publish_date=date.today(),
                category_id=1,
                org_id=1,
                source_url=f"{source.source_url.rstrip('/')}/sample-{date.today()}",
                summary="用于验证采集链路是否打通的演示数据。",
                content="这是一条 mock 采集数据。",
            )
        ]

