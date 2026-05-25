from sqlalchemy import BigInteger, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from party_learning.db.base import Base


class Organization(Base):
    __tablename__ = "organization"

    org_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    org_name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    org_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    parent_org_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("organization.org_id"),
        nullable=True,
    )
    contact_person: Mapped[str | None] = mapped_column(String(50), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    remark: Mapped[str | None] = mapped_column(Text(), nullable=True)

    parent = relationship("Organization", remote_side=[org_id], backref="children")
    articles = relationship("Article", back_populates="organization")
