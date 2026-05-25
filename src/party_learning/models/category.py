from sqlalchemy import BigInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from party_learning.db.base import Base


class Category(Base):
    __tablename__ = "category"

    category_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    category_name: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text(), nullable=True)
    sort_order: Mapped[int] = mapped_column(default=0)
    status: Mapped[int] = mapped_column(default=1)

    articles = relationship("Article", back_populates="category")
