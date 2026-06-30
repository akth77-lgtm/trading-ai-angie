from datetime import datetime, timezone
from types import SimpleNamespace


def seed_settings(client, **overrides) -> None:
    payload = {
        "jump_threshold": 0.01,
        "stop_loss_pct": 0.05,
        "trailing_pct": 0.03,
        "max_positions": 5,
        "base_order_qty": 1.0,
        "max_position_qty": 10.0,
        "sharia_filter_enabled": False,
    }
    payload.update(overrides)
    response = client.put("/database/settings/current", json=payload)
    assert response.status_code == 200


def _seed_losing_learning_records(db, service, symbol: str, entry_reason: str, count: int) -> None:
    from app.modules.database.schemas import TradeCreate

    for index in range(count):
        trade = service.create_trade(
            db,
            TradeCreate(
                symbol=symbol,
                side="buy",
                entry_price=100.0 + index,
                qty=1.0,
                status="open",
                source="test",
            ),
        )
        service.upsert_trade_learning_record(
            db,
            trade,
            horizon="intraday",
            entry_reason=entry_reason,
            entry_confidence=0.9,
            entry_change_pct=-0.03,
            open_positions_at_entry=0,
        )
        trade = service.close_trade(db, trade, exit_price=95.0 + index)
        service.upsert_trade_learning_record(
            db,
            trade,
            horizon="intraday",
            exit_reason="time_stop_exit",
            exit_confidence=1.0,
            exit_change_pct=-0.01,
            open_positions_at_exit=0,
        )


def test_autopilot_blocks_buy_when_learning_history_is_poor(client, monkeypatch) -> None:
    from app.modules.angie_engine.autopilot import autopilot_service
    from app.modules.angie_engine.schemas import SignalResponse
    from app.modules.database.connection import SessionLocal
    from app.modules.database.service import DatabaseService

    seed_settings(client)
    service = DatabaseService()
    symbol = "LGRD"

    with SessionLocal() as db:
        _seed_losing_learning_records(db, service, symbol, "dip_entry", 3)

    monkeypatch.setattr(
        autopilot_service,
        "_build_reversion_signal",
        lambda *args, **kwargs: SignalResponse(
            symbol=symbol,
            action="buy",
            confidence=0.95,
            price=120.0,
            change_pct=-0.04,
            reason="dip_entry",
        ),
    )
    monkeypatch.setattr(autopilot_service, "_can_trade_now", lambda *args, **kwargs: True)
    monkeypatch.setattr(
        autopilot_service.engine_service.order_service,
        "get_account_summary",
        lambda: SimpleNamespace(available_funds=10000.0),
    )

    with SessionLocal() as db:
        response = autopilot_service._run_reversion_strategy(
            db=db,
            symbol=symbol,
            horizon="intraday",
            lookback_points=6,
            quote_context={"price": 120.0, "timestamp": datetime.now(timezone.utc)},
        )

    assert response.action == "hold"
    assert response.reason == "learning_guard_blocked"


def test_autopilot_allows_buy_when_learning_history_is_insufficient(client, monkeypatch) -> None:
    from app.modules.angie_engine.autopilot import autopilot_service
    from app.modules.angie_engine.schemas import SignalResponse
    from app.modules.database.connection import SessionLocal

    seed_settings(client)

    monkeypatch.setattr(
        autopilot_service,
        "_build_reversion_signal",
        lambda *args, **kwargs: SignalResponse(
            symbol="NEW1",
            action="buy",
            confidence=0.85,
            price=250.0,
            change_pct=-0.02,
            reason="dip_entry",
        ),
    )
    monkeypatch.setattr(
        autopilot_service.engine_service.order_service,
        "get_account_summary",
        lambda: SimpleNamespace(available_funds=10000.0),
    )
    monkeypatch.setattr(
        autopilot_service.engine_service.risk_service,
        "evaluate",
        lambda *args, **kwargs: SimpleNamespace(allowed=True, approved_quantity=1.0, reason=None),
    )
    monkeypatch.setattr(
        autopilot_service.engine_service.order_service,
        "place_order",
        lambda *args, **kwargs: SimpleNamespace(
            order_id="test-order",
            broker_order_id="broker-order",
            status="filled",
            filled_qty=1.0,
        ),
    )
    monkeypatch.setattr(autopilot_service, "_can_trade_now", lambda *args, **kwargs: True)

    with SessionLocal() as db:
        response = autopilot_service._run_reversion_strategy(
            db=db,
            symbol="NEW1",
            horizon="intraday",
            lookback_points=6,
            quote_context={"price": 250.0, "timestamp": datetime.now(timezone.utc)},
        )

    assert response.action == "buy"