from __future__ import annotations

from app.modules.database.connection import SessionLocal
from app.modules.database.service import DatabaseService


def main() -> None:
    service = DatabaseService()
    db = SessionLocal()
    try:
        result = service.sync_sharia_profiles_from_halalsignalz(db)
    finally:
        db.close()

    print(f"Synced {result['synced']} symbols from {result['source_url']}")


if __name__ == "__main__":
    main()
