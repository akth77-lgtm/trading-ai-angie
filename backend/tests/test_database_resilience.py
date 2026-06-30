def test_list_open_trades_recovers_when_trades_table_missing(client) -> None:
    from app.modules.database.connection import SessionLocal
    from app.modules.database.models import Trade
    from app.modules.database.service import DatabaseService

    service = DatabaseService()

    with SessionLocal() as db:
        Trade.__table__.drop(bind=db.bind, checkfirst=True)
        trades = service.list_open_trades(db)
        open_positions = service.count_open_positions(db)

    assert trades == []
    assert open_positions == 0


def test_get_latest_settings_recovers_when_settings_table_missing(client) -> None:
    from app.modules.database.connection import SessionLocal
    from app.modules.database.models import Setting
    from app.modules.database.service import DatabaseService

    service = DatabaseService()

    with SessionLocal() as db:
        Setting.__table__.drop(bind=db.bind, checkfirst=True)
        settings = service.get_latest_settings(db)

    assert settings is None