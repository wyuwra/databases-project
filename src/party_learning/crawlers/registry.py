from party_learning.crawlers.base import BaseCrawler
from party_learning.crawlers.http_json_crawler import HttpJsonCrawler
from party_learning.crawlers.mock_crawler import MockCrawler
from party_learning.crawlers.rss_crawler import RssCrawler

_CRAWLERS: dict[str, BaseCrawler] = {
    MockCrawler.source_type: MockCrawler(),
    HttpJsonCrawler.source_type: HttpJsonCrawler(),
    RssCrawler.source_type: RssCrawler(),
}


def get_crawler(source_type: str) -> BaseCrawler:
    return _CRAWLERS.get(source_type, _CRAWLERS[MockCrawler.source_type])
