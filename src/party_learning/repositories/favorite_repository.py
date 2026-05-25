from sqlalchemy import select
from sqlalchemy.orm import Session

from party_learning.models.favorite_article import FavoriteArticle


class FavoriteRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_article_ids_by_learner(self, learner_id: int) -> set[int]:
        stmt = select(FavoriteArticle.article_id).where(FavoriteArticle.learner_id == learner_id)
        return {int(x) for x in self.db.scalars(stmt).all()}

    def create_favorite(self, *, learner_id: int, article_id: int) -> tuple[FavoriteArticle, bool]:
        existing = self.db.scalar(
            select(FavoriteArticle).where(
                FavoriteArticle.learner_id == learner_id,
                FavoriteArticle.article_id == article_id,
            )
        )
        if existing is not None:
            return existing, False

        favorite = FavoriteArticle(learner_id=learner_id, article_id=article_id)
        self.db.add(favorite)
        self.db.commit()
        self.db.refresh(favorite)
        return favorite, True

    def remove_favorite(self, *, learner_id: int, article_id: int) -> bool:
        existing = self.db.scalar(
            select(FavoriteArticle).where(
                FavoriteArticle.learner_id == learner_id,
                FavoriteArticle.article_id == article_id,
            )
        )
        if existing is None:
            return False
        self.db.delete(existing)
        self.db.commit()
        return True

