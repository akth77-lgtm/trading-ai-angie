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
        "sharia_filter_enabled": True,
        "sharia_unknown_mode": "warn",
        "sharia_compliant_symbols": None,
        "sharia_non_compliant_riba_symbols": None,
        "sharia_non_compliant_alcohol_symbols": None,
        "sharia_non_compliant_pork_symbols": None,
    }
    payload.update(overrides)
    response = client.put("/database/settings/current", json=payload)
    assert response.status_code == 200


def test_autopilot_blocks_non_compliant_buy(client, monkeypatch) -> None:
    from app.modules.angie_engine.autopilot import autopilot_service
    from app.modules.angie_engine.schemas import SignalResponse
    from app.modules.database.connection import SessionLocal
    from app.modules.database.schemas import ShariaScreeningProfileUpsert
    from app.modules.database.service import DatabaseService

    seed_settings(client)

    symbol = "NCOMP"

    with SessionLocal() as db:
        DatabaseService().upsert_sharia_profile(
            db,
            ShariaScreeningProfileUpsert(
                symbol=symbol,
                compliance_status="non_compliant",
                source="test",
            ),
        )

    monkeypatch.setattr(
        autopilot_service,
        "_build_reversion_signal",
        lambda *args, **kwargs: SignalResponse(
            symbol=symbol,
            action="buy",
            confidence=0.9,
            price=101.0,
            change_pct=-0.03,
            reason="dip_entry",
        ),
    )

    with SessionLocal() as db:
        response = autopilot_service._run_reversion_strategy(
            db=db,
            symbol=symbol,
            horizon="intraday",
            lookback_points=6,
            quote_context={"price": 101.0, "timestamp": datetime.now(timezone.utc)},
        )
        trades = DatabaseService().list_trades(db, limit=20, offset=0)
        logs = DatabaseService().list_angie_logs(db, limit=20, offset=0)

    assert response.action == "hold"
    assert response.reason == "sharia_category_non_compliant"
    assert not [trade for trade in trades if trade.symbol == symbol and trade.status == "open"]
    assert any(log.event_type == "trade_blocked" and log.symbol == symbol for log in logs)


def test_autopilot_allows_unknown_buy_in_warn_mode(client, monkeypatch) -> None:
    from app.modules.angie_engine.autopilot import autopilot_service
    from app.modules.angie_engine.schemas import SignalResponse
    from app.modules.database.connection import SessionLocal
    from app.modules.database.service import DatabaseService

    seed_settings(client)

    monkeypatch.setattr(
        autopilot_service,
        "_build_reversion_signal",
        lambda *args, **kwargs: SignalResponse(
            symbol="ZZZZ",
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
            symbol="ZZZZ",
            horizon="intraday",
            lookback_points=6,
            quote_context={"price": 250.0, "timestamp": datetime.now(timezone.utc)},
        )
        trade = DatabaseService().get_open_trade_by_symbol(db, "ZZZZ")
        logs = DatabaseService().list_angie_logs(db, limit=20, offset=0)

    assert response.action == "buy"
    assert trade is not None
    assert trade.symbol == "ZZZZ"
    assert any(log.event_type == "sharia_warning" and log.symbol == "ZZZZ" for log in logs)


def test_autopilot_blocks_by_financial_screener(client, monkeypatch) -> None:
    from app.modules.angie_engine.autopilot import autopilot_service
    from app.modules.angie_engine.schemas import SignalResponse
    from app.modules.database.connection import SessionLocal
    from app.modules.database.schemas import ShariaScreeningProfileUpsert
    from app.modules.database.service import DatabaseService

    seed_settings(
        client,
        sharia_use_financial_screener=True,
        sharia_unknown_mode="warn",
        sharia_debt_equity_max=0.33,
        sharia_interest_sales_max=0.05,
        sharia_receivables_market_cap_max=0.33,
        sharia_non_compliant_riba_symbols=None,
        sharia_non_compliant_alcohol_symbols=None,
        sharia_non_compliant_pork_symbols=None,
    )

    with SessionLocal() as db:
        DatabaseService().upsert_sharia_profile(
            db,
            ShariaScreeningProfileUpsert(
                symbol="AAPL",
                compliance_status="compliant",
                debt_equity=0.60,
                interest_sales=0.01,
                receivables_market_cap=0.10,
                source="test",
            ),
        )

    monkeypatch.setattr(
        autopilot_service,
        "_build_reversion_signal",
        lambda *args, **kwargs: SignalResponse(
            symbol="AAPL",
            action="buy",
            confidence=0.9,
            price=101.0,
            change_pct=-0.03,
            reason="dip_entry",
        ),
    )
    monkeypatch.setattr(autopilot_service, "_can_trade_now", lambda *args, **kwargs: True)

    with SessionLocal() as db:
        response = autopilot_service._run_reversion_strategy(
            db=db,
            symbol="AAPL",
            horizon="intraday",
            lookback_points=6,
            quote_context={"price": 101.0, "timestamp": datetime.now(timezone.utc)},
        )

    assert response.action == "hold"
    assert response.reason == "sharia_screener_fail"