import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = PROJECT_ROOT / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from party_learning.db.base import Base
from party_learning.db.schema_sync import ensure_default_user_accounts, ensure_source_config_columns
from party_learning.db.session import engine
from party_learning import models  # noqa: F401


def main() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_source_config_columns(engine)
    ensure_default_user_accounts(engine)
    print("Database tables created.")


if __name__ == "__main__":
    main()
