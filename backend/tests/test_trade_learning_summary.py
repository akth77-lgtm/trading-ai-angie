from app.modules.database.connection import SessionLocal
from app.modules.database.schemas import TradeCreate
from app.modules.database.service import DatabaseService


def test_trade_learning_summary_endpoint(client) -> None:
    from app.modules.database.models import Trade, TradeLearningRecord

    service = DatabaseService()

    with SessionLocal() as db:
        db.query(TradeLearningRecord).delete()
        db.query(Trade).delete()
        db.commit()

        buy_trade = service.create_trade(
            db,
            TradeCreate(
                symbol="AAPL",
                side="buy",
                entry_price=100.0,
                qty=2.0,
                status="open",
            ),
        )
        service.upsert_trade_learning_record(
            db,
            buy_trade,
            horizon="intraday",
            entry_reason="dip_entry",
            entry_confidence=0.8,
            entry_change_pct=-0.04,
            open_positions_at_entry=0,
        )
        closed_trade = service.close_trade(db, buy_trade, exit_price=110.0)
        service.upsert_trade_learning_record(
            db,
            closed_trade,
            horizon="intraday",
            exit_reason="rebound_exit",
            exit_confidence=0.7,
            exit_change_pct=0.03,
            open_positions_at_exit=0,
        )

        losing_trade = service.create_trade(
            db,
            TradeCreate(
                symbol="MSFT",
                side="buy",
                entry_price=50.0,
                qty=1.0,
                status="open",
            ),
        )
        service.upsert_trade_learning_record(
            db,
            losing_trade,
            horizon="intraday",
            entry_reason="dip_entry",
            entry_confidence=0.5,
            entry_change_pct=-0.02,
            open_positions_at_entry=0,
        )
        losing_trade = service.close_trade(db, losing_trade, exit_price=45.0)
        service.upsert_trade_learning_record(
            db,
            losing_trade,
            horizon="intraday",
            exit_reason="time_stop_exit",
            exit_confidence=1.0,
            exit_change_pct=-0.01,
            open_positions_at_exit=0,
        )

        second_symbol = service.create_trade(
            db,
            TradeCreate(
                symbol="NVDA",
                side="buy",
                entry_price=200.0,
                qty=1.0,
                status="open",
            ),
        )
        service.upsert_trade_learning_record(
            db,
            second_symbol,
            horizon="intraday",
            entry_reason="dip_entry",
            entry_confidence=0.6,
            entry_change_pct=-0.015,
            open_positions_at_entry=0,
        )
        second_symbol = service.close_trade(db, second_symbol, exit_price=212.0)
        service.upsert_trade_learning_record(
            db,
            second_symbol,
            horizon="intraday",
            exit_reason="rebound_exit",
            exit_confidence=0.8,
            exit_change_pct=0.02,
            open_positions_at_exit=0,
        )

    response = client.get("/database/trades/learning-summary")
    assert response.status_code == 200
    payload = response.json()

    assert payload["total_records"] == 3
    assert payload["closed_records"] == 3
    assert payload["profitable_records"] == 2
    assert payload["losing_records"] == 1
    assert payload["best_entry_reason"] == "dip_entry"
    assert payload["worst_entry_reason"] == "dip_entry"
    assert len(payload["by_entry_reason"]) == 1
    assert payload["by_entry_reason"][0]["reason"] == "dip_entry"
    assert len(payload["by_symbol"]) == 3
    assert payload["by_symbol"][0]["symbol"] == "AAPL"
    assert {item["symbol"] for item in payload["by_symbol"]} == {"AAPL", "MSFT", "NVDA"}