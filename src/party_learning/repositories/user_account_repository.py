from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from party_learning.core.auth import hash_password, verify_password
from party_learning.models.user_account import UserAccount


class UserAccountRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_username(self, username: str) -> UserAccount | None:
        stmt = select(UserAccount).where(UserAccount.username == username)
        return self.db.scalar(stmt)

    def authenticate(self, *, username: str, password: str) -> UserAccount | None:
        account = self.get_by_username(username)
        if account is None or not account.is_active:
            return None
        if not verify_password(password, account.password_hash):
            return None

        account.last_login_at = datetime.now()
        self.db.commit()
        self.db.refresh(account)
        return account

    def create_account(
        self,
        *,
        learner_id: int,
        username: str,
        password: str,
        role: str = "user",
        is_active: int = 1,
    ) -> tuple[UserAccount, bool]:
        existing = self.get_by_username(username)
        if existing is not None:
            return existing, False

        account = UserAccount(
            learner_id=learner_id,
            username=username,
            password_hash=hash_password(password),
            role=role,
            is_active=is_active,
        )
        self.db.add(account)
        self.db.commit()
        self.db.refresh(account)
        return account, True
