from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, func
from sqlalchemy.orm import Mapped, mapped_column

from party_learning.db.base import Base


class IngestRunLog(Base):
    __tablename__ = "ingest_run_log"

    run_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    total_fetched_count: Mapped[int] = mapped_column(default=0)
    total_inserted_count: Mapped[int] = mapped_column(default=0)
    total_updated_count: Mapped[int] = mapped_column(default=0)
    total_skipped_existing_count: Mapped[int] = mapped_column(default=0)
    total_failed_count: Mapped[int] = mapped_column(default=0)
    status: Mapped[str] = mapped_column(String(20), default="success")
    message: Mapped[str | None] = mapped_column(String(500), nullable=True)
