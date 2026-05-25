from collections.abc import Iterable
from datetime import date

from sqlalchemy import false, func, or_, select
from sqlalchemy.orm import Session, selectinload

from party_learning.models.article import Article
from party_learning.models.article_delete_history import ArticleDeleteHistory
from party_learning.models.favorite_article import FavoriteArticle


class ArticleRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_recent(self, limit: int = 20) -> list[Article]:
        stmt = select(Article).order_by(Article.updated_at.desc()).limit(limit)
        return list(self.db.scalars(stmt))

    def list_recent_real(self, limit: int = 20) -> list[Article]:
        return self.search_articles(include_demo=False, sort="updated_desc", limit=limit)

    def count_all(self) -> int:
        stmt = select(func.count(Article.article_id))
        return int(self.db.scalar(stmt) or 0)

    def count_real(self) -> int:
        return self.count_search_results(include_demo=False)

    def search_articles(
        self,
        *,
        keyword: str | None = None,
        source_id: int | None = None,
        category_id: int | None = None,
        favorite_status: str = "all",
        learner_id: int | None = None,
        include_demo: bool = False,
        sort: str = "updated_desc",
        limit: int = 100,
    ) -> list[Article]:
        stmt = self._search_stmt(
            keyword=keyword,
            source_id=source_id,
            category_id=category_id,
            favorite_status=favorite_status,
            learner_id=learner_id,
            include_demo=include_demo,
        )

        if sort == "publish_desc":
            stmt = stmt.order_by(Article.publish_date.desc(), Article.updated_at.desc())
        elif sort == "publish_asc":
            stmt = stmt.order_by(Article.publish_date.asc(), Article.updated_at.desc())
        elif sort == "title_asc":
            stmt = stmt.order_by(Article.title.asc(), Article.updated_at.desc())
        else:
            stmt = stmt.order_by(Article.updated_at.desc())

        return list(self.db.scalars(stmt.limit(limit)))

    def count_search_results(
        self,
        *,
        keyword: str | None = None,
        source_id: int | None = None,
        category_id: int | None = None,
        favorite_status: str = "all",
        learner_id: int | None = None,
        include_demo: bool = False,
    ) -> int:
        stmt = self._search_stmt(
            keyword=keyword,
            source_id=source_id,
            category_id=category_id,
            favorite_status=favorite_status,
            learner_id=learner_id,
            include_demo=include_demo,
        ).subquery()
        return int(self.db.scalar(select(func.count()).select_from(stmt)) or 0)

    def _search_stmt(
        self,
        *,
        keyword: str | None,
        source_id: int | None,
        category_id: int | None,
        favorite_status: str,
        learner_id: int | None,
        include_demo: bool,
    ):
        stmt = select(Article).options(
            selectinload(Article.category),
            selectinload(Article.source),
        )

        if not include_demo:
            stmt = stmt.where(
                or_(
                    Article.source_url.is_(None),
                    (
                        Article.source_url.not_like("https://demo.local/%")
                        & Article.source_url.not_like("ftp://demo.local/%")
                    ),
                )
            )

        if keyword:
            keyword_like = f"%{keyword}%"
            stmt = stmt.where(
                or_(
                    Article.title.like(keyword_like),
                    Article.summary.like(keyword_like),
                    Article.keyword_text.like(keyword_like),
                )
            )

        if source_id is not None:
            stmt = stmt.where(Article.source_id == source_id)

        if category_id is not None:
            stmt = stmt.where(Article.category_id == category_id)

        if favorite_status in {"favorited", "unfavorited"}:
            if learner_id is None:
                stmt = stmt.where(false())
            else:
                favorite_article_ids = select(FavoriteArticle.article_id).where(
                    FavoriteArticle.learner_id == learner_id
                )
                if favorite_status == "favorited":
                    stmt = stmt.where(Article.article_id.in_(favorite_article_ids))
                else:
                    stmt = stmt.where(Article.article_id.not_in(favorite_article_ids))

        return stmt

    def list_existing_source_urls(self, urls: Iterable[str]) -> set[str]:
        url_list = [x for x in urls if x]
        if not url_list:
            return set()
        stmt = select(Article.source_url).where(Article.source_url.in_(url_list))
        return {str(x) for x in self.db.scalars(stmt).all() if x}

    def upsert_article(
        self,
        *,
        title: str,
        publish_date: date,
        category_id: int,
        org_id: int,
        source_id: int | None,
        source_url: str | None = None,
        author_name: str | None = None,
        keyword_text: str | None = None,
        summary: str | None = None,
        content: str | None = None,
    ) -> tuple[Article, bool]:
        """
        Return (article, created_flag).
        Upsert rule:
        1) If source_url exists and already present, update that row.
        2) Else fallback to (title, publish_date, org_id) identity.
        """
        target: Article | None = None

        if source_url:
            target = self.db.scalar(select(Article).where(Article.source_url == source_url))
        if target is None:
            target = self.db.scalar(
                select(Article).where(
                    Article.title == title,
                    Article.publish_date == publish_date,
                    Article.org_id == org_id,
                )
            )

        created = False
        if target is None:
            target = Article(
                title=title,
                publish_date=publish_date,
                category_id=category_id,
                org_id=org_id,
                source_id=source_id,
                source_url=source_url,
                author_name=author_name,
                keyword_text=keyword_text,
                summary=summary,
                content=content,
                is_manual=0 if source_id else 1,
                sync_status="synced" if source_id else "manual",
            )
            self.db.add(target)
            created = True
        else:
            target.title = title
            target.publish_date = publish_date
            target.category_id = category_id
            target.org_id = org_id
            target.source_id = source_id
            target.source_url = source_url
            target.author_name = author_name
            target.keyword_text = keyword_text
            target.summary = summary
            target.content = content
            target.sync_status = "synced" if source_id else "manual"

        return target, created

    def upsert_many(self, rows: Iterable[dict]) -> tuple[int, int]:
        inserted = 0
        updated = 0
        for row in rows:
            _, created = self.upsert_article(**row)
            if created:
                inserted += 1
            else:
                updated += 1
        return inserted, updated

    def delete_with_history(
        self,
        *,
        article_id: int,
        deleted_by_learner_id: int | None,
        delete_reason: str | None,
    ) -> bool:
        article = self.db.get(Article, article_id)
        if article is None:
            return False

        favorite_count = int(
            self.db.scalar(
                select(func.count(FavoriteArticle.favorite_id)).where(
                    FavoriteArticle.article_id == article_id
                )
            )
            or 0
        )

        history = ArticleDeleteHistory(
            article_id=article.article_id,
            title=article.title,
            source_url=article.source_url,
            source_id=article.source_id,
            category_id=article.category_id,
            org_id=article.org_id,
            publish_date=article.publish_date,
            sync_status=article.sync_status,
            favorite_count=favorite_count,
            deleted_by_learner_id=deleted_by_learner_id,
            delete_reason=delete_reason,
        )
        self.db.add(history)

        self.db.query(FavoriteArticle).filter(FavoriteArticle.article_id == article_id).delete(
            synchronize_session=False
        )
        self.db.delete(article)
        self.db.commit()
        return True

    def list_delete_history(self, limit: int = 20, *, include_demo: bool = False) -> list[ArticleDeleteHistory]:
        stmt = (
            select(ArticleDeleteHistory)
            .options(selectinload(ArticleDeleteHistory.deleted_by))
        )
        if not include_demo:
            stmt = stmt.where(
                or_(
                    ArticleDeleteHistory.source_url.is_(None),
                    (
                        ArticleDeleteHistory.source_url.not_like("https://demo.local/%")
                        & ArticleDeleteHistory.source_url.not_like("ftp://demo.local/%")
                    ),
                )
            )
        stmt = stmt.order_by(ArticleDeleteHistory.deleted_at.desc()).limit(limit)
        return list(self.db.scalars(stmt))
