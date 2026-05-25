from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from party_learning.models.source_config import SourceConfig


class SourceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_enabled(self) -> list[SourceConfig]:
        stmt = select(SourceConfig).where(SourceConfig.is_enabled == 1).order_by(SourceConfig.source_id.asc())
        return list(self.db.scalars(stmt))

    def list_all(self) -> list[SourceConfig]:
        stmt = select(SourceConfig).order_by(SourceConfig.is_enabled.desc(), SourceConfig.source_id.asc())
        return list(self.db.scalars(stmt))

    def count_enabled(self) -> int:
        stmt = select(func.count(SourceConfig.source_id)).where(SourceConfig.is_enabled == 1)
        return int(self.db.scalar(stmt) or 0)

    def create_source(
        self,
        *,
        source_name: str,
        source_url: str,
        source_display_name: str | None = None,
        source_type: str = "rss",
        is_enabled: int = 1,
        fetch_interval_minutes: int = 60,
        parser_name: str | None = "rss_default",
        remark: str | None = None,
    ) -> tuple[SourceConfig, bool]:
        existing = self.db.scalar(
            select(SourceConfig).where(
                or_(SourceConfig.source_name == source_name, SourceConfig.source_url == source_url)
            )
        )
        if existing is not None:
            return existing, False

        source = SourceConfig(
            source_name=source_name,
            source_display_name=source_display_name,
            source_url=source_url,
            source_type=source_type,
            is_enabled=is_enabled,
            fetch_interval_minutes=fetch_interval_minutes,
            parser_name=parser_name,
            remark=remark,
        )
        self.db.add(source)
        self.db.commit()
        self.db.refresh(source)
        return source, True

    def set_enabled(self, *, source_id: int, is_enabled: int) -> bool:
        source = self.db.get(SourceConfig, source_id)
        if source is None:
            return False

        source.is_enabled = 1 if is_enabled else 0
        self.db.commit()
        return True
