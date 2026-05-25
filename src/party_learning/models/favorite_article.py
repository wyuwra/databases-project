from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from party_learning.db.base import Base


class FavoriteArticle(Base):
    __tablename__ = "favorite_article"
    __table_args__ = (
        UniqueConstraint("learner_id", "article_id", name="uq_favorite_learner_article"),
    )

    favorite_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    learner_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("learner.learner_id"), index=True)
    article_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("article.article_id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    learner = relationship("Learner", back_populates="favorites")
    article = relationship("Article", back_populates="favorites")
