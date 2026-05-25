from sqlalchemy import select
from sqlalchemy.orm import Session

from party_learning.models.learner import Learner


class LearnerRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def list_active(self, limit: int = 200) -> list[Learner]:
        stmt = (
            select(Learner)
            .where(Learner.status == 1)
            .order_by(Learner.learner_id.asc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt))

