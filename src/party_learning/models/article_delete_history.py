from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from party_learning.db.base import Base


class ArticleDeleteHistory(Base):
    __tablename__ = "article_delete_history"

    delete_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    article_id: Mapped[int] = mapped_column(BigInteger, index=True)
    title: Mapped[str] = mapped_column(String(300))
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    source_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    category_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    org_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    publish_date: Mapped[date | None] = mapped_column(Date(), nullable=True)
    sync_status: Mapped[str | None] = mapped_column(String(20), nullable=True)
    favorite_count: Mapped[int] = mapped_column(default=0)
    deleted_by_learner_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("learner.learner_id"),
        nullable=True,
    )
    delete_reason: Mapped[str | None] = mapped_column(String(300), nullable=True)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    deleted_by = relationship("Learner")
