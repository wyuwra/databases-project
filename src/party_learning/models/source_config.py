from sqlalchemy import BigInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from party_learning.db.base import Base


class SourceConfig(Base):
    __tablename__ = "source_config"

    source_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    source_display_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source_url: Mapped[str] = mapped_column(String(500))
    source_type: Mapped[str] = mapped_column(String(50), default="mock")
    is_enabled: Mapped[int] = mapped_column(default=1)
    fetch_interval_minutes: Mapped[int] = mapped_column(default=60)
    parser_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    remark: Mapped[str | None] = mapped_column(Text(), nullable=True)

    articles = relationship("Article", back_populates="source")
