from sqlalchemy import BigInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from party_learning.db.base import Base


class Learner(Base):
    __tablename__ = "learner"

    learner_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    learner_name: Mapped[str] = mapped_column(String(50), index=True)
    gender: Mapped[str | None] = mapped_column(String(10), nullable=True)
    department: Mapped[str | None] = mapped_column(String(100), nullable=True)
    party_branch: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[int] = mapped_column(default=1)

    favorites = relationship("FavoriteArticle", back_populates="learner", cascade="all, delete-orphan")
    account = relationship("UserAccount", back_populates="learner", uselist=False, cascade="all, delete-orphan")
