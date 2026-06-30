from datetime import datetime, timezone


def seed_settings(client, **overrides) -> None:
    payload = {
        "jump_threshold": 0.01,
        "stop_loss_pct": 0.05,
        "trailing_pct": 0.03,
        "max_positions": 5,
        "base_order_qty": 1.0,
        "max_position_qty": 10.0,
        "filter_require_above_sma50": True,
        "filter_max_drop_pct": 0.10,
        "filter_min_volume": 25000,
        "filter_max_spread_pct": 0.015,
    }
    payload.update(overrides)
    response = client.put("/database/settings/current", json=payload)
    assert response.status_code == 200


def _seed_prices(db, symbol: str) -> None:
    from app.modules.market_data.schemas import MarketSnapshotCreate
    from app.modules.market_data.service import MarketDataService

    service = MarketDataService()
    service.create_snapshot(
        db,
        MarketSnapshotCreate(symbol=symbol, price=102.0, timestamp=datetime(2026, 3, 15, 14, 0, tzinfo=timezone.utc)),
    )
    service.create_snapshot(
        db,
        MarketSnapshotCreate(symbol=symbol, price=100.0, timestamp=datetime(2026, 3, 15, 14, 1, tzinfo=timezone.utc)),
    )
    service.create_snapshot(
        db,
        MarketSnapshotCreate(symbol=symbol, price=96.0, timestamp=datetime(2026, 3, 15, 14, 2, tzinfo=timezone.utc)),
    )


def test_intraday_blocks_buy_below_sma50(client, monkeypatch) -> None:
    from app.modules.angie_engine.autopilot import autopilot_service
    from app.modules.database.connection import SessionLocal

    seed_settings(client)
    symbol = "SMAA"
    monkeypatch.setattr(autopilot_service.market_data_service, "get_daily_sma", lambda *args, **kwargs: 98.0)

    with SessionLocal() as db:
        _seed_prices(db, symbol)
        response = autopilot_service._build_reversion_signal(
            db=db,
            symbol=symbol,
            horizon="intraday",
            lookback_points=6,
            quote_context={"minute_volume": 50000.0, "spread_pct": 0.004},
        )

    assert response.action == "hold"
    assert response.reason == "below_sma50"


def test_scalp_allows_buy_below_sma50_when_liquid_and_tight(client, monkeypatch) -> None:
    from app.modules.angie_engine.autopilot import autopilot_service
    from app.modules.database.connection import SessionLocal

    seed_settings(client)
    monkeypatch.setattr(autopilot_service.market_data_service, "get_daily_sma", lambda *args, **kwargs: 98.0)

    with SessionLocal() as db:
        _seed_prices(db, "NVDA")
        response = autopilot_service._build_reversion_signal(
            db=db,
            symbol="NVDA",
            horizon="scalp",
            lookback_points=6,
            quote_context={"minute_volume": 50000.0, "spread_pct": 0.004},
        )

    assert response.action == "buy"
    assert response.reason == "dip_entry"
