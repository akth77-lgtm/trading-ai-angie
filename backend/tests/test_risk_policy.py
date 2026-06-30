from app.modules.risk_manager.service import RiskManagerService
from app.modules.risk_manager.schemas import RiskCheckRequest


def seed_settings(client) -> None:
    payload = {
        "jump_threshold": 0.01,
        "stop_loss_pct": 0.05,
        "trailing_pct": 0.03,
        "max_positions": 5,
        "base_order_qty": 1.0,
        "max_position_qty": 10.0,
    }
    response = client.put("/database/settings/current", json=payload)
    assert response.status_code == 200


def test_buy_blocked_when_broker_funds_unavailable(client) -> None:
    from app.modules.database.connection import SessionLocal

    seed_settings(client)

    with SessionLocal() as db:
        result = RiskManagerService().evaluate(
            db,
            RiskCheckRequest(
                symbol="AAPL",
                quantity=1.0,
                side="buy",
                price=150.0,
                available_funds=None,
            ),
        )

    assert result.allowed is False
    assert result.reason == "broker_funds_unavailable"


def test_sell_allowed_even_when_broker_funds_unavailable(client) -> None:
    from app.modules.database.connection import SessionLocal

    seed_settings(client)

    with SessionLocal() as db:
        result = RiskManagerService().evaluate(
            db,
            RiskCheckRequest(
                symbol="AAPL",
                quantity=1.0,
                side="sell",
                price=150.0,
                available_funds=None,
            ),
        )

    assert result.allowed is True
    assert result.approved_quantity == 1.0
