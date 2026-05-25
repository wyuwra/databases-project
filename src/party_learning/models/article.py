from datetime import date, datetime

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from party_learning.db.base import Base


class Article(Base):
    __tablename__ = "article"
    __table_args__ = (
        UniqueConstraint("source_url", name="uq_article_source_url"),
    )

    article_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    title: Mapped[str] = mapped_column(String(300), index=True)
    publish_date: Mapped[date] = mapped_column(Date())
    author_name: Mapped[str | None] = mapped_column(String(50), nullable=True)
    keyword_text: Mapped[str | None] = mapped_column(String(300), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text(), nullable=True)
    content: Mapped[str | None] = mapped_column(Text(), nullable=True)
    # Keep URL length within MySQL utf8mb4 unique-index byte limits.
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    source_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("source_config.source_id"),
        nullable=True,
    )
    category_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("category.category_id"))
    org_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("organization.org_id"))

    sync_status: Mapped[str] = mapped_column(String(20), default="pending")
    is_manual: Mapped[int] = mapped_column(default=1)
    is_key_article: Mapped[int] = mapped_column(default=0)
    study_count: Mapped[int] = mapped_column(default=0)
    click_count: Mapped[int] = mapped_column(default=0)
    editor_note: Mapped[str | None] = mapped_column(String(300), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    category = relationship("Category", back_populates="articles")
    organization = relationship("Organization", back_populates="articles")
    source = relationship("SourceConfig", back_populates="articles")
    favorites = relationship("FavoriteArticle", back_populates="article", cascade="all, delete-orphan")
