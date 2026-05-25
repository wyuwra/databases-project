import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_PATH = PROJECT_ROOT / "src"
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from party_learning.db.session import SessionLocal
from party_learning.services.ingest_service import IngestService


def main() -> None:
    db = SessionLocal()
    try:
        results = IngestService(db).run_once()
        for row in results:
            print(row.model_dump())
    finally:
        db.close()


if __name__ == "__main__":
    main()
