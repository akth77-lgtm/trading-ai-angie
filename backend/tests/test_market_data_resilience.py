from datetime import datetime, timezone


def test_create_snapshot_recovers_when_market_prices_table_missing(client, monkeypatch) -> None:
    from sqlalchemy.exc import OperationalError

    from app.modules.database.connection import SessionLocal
    from app.modules.market_data.schemas import MarketSnapshotCreate
    from app.modules.market_data.service import MarketDataService

    service = MarketDataService()
    original_initialize_database = service.__class__.__module__

    with SessionLocal() as db:
        original_commit = db.commit
        calls = {"count": 0}
        recovered = {"called": False}

        def fake_initialize_database():
            recovered["called"] = True

        def flaky_commit():
            calls["count"] += 1
            if calls["count"] == 1:
                raise OperationalError(
                    "INSERT INTO market_prices ...",
                    {"symbol": "TURB"},
                    Exception("no such table: market_prices"),
                )
            return original_commit()

        monkeypatch.setattr("app.modules.market_data.service.initialize_database", fake_initialize_database)
        monkeypatch.setattr(db, "commit", flaky_commit)

        record = service.create_snapshot(
            db,
            MarketSnapshotCreate(
                symbol="TURB",
                price=3.8,
                timestamp=datetime(2026, 3, 16, 9, 14, tzinfo=timezone.utc),
            ),
        )

    assert recovered["called"] is True
    assert calls["count"] == 2
    assert record.symbol == "TURB"