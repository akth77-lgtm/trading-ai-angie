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


def test_market_snapshot_and_signal_flow(client) -> None:
    seed_settings(client)

    snapshot_1 = {
        "symbol": "AAPL",
        "price": 100.0,
        "timestamp": "2026-02-12T08:35:00Z",
    }
    snapshot_2 = {
        "symbol": "AAPL",
        "price": 102.0,
        "timestamp": "2026-02-12T08:36:00Z",
    }

    response = client.post("/market-data/snapshot", json=snapshot_1)
    assert response.status_code == 201

    response = client.post("/market-data/snapshot", json=snapshot_2)
    assert response.status_code == 201

    response = client.get("/market-data/history/AAPL?limit=5&offset=0")
    assert response.status_code == 200
    assert len(response.json()) >= 2

    response = client.post("/angie-engine/signal", json={"symbol": "AAPL", "horizon": "1m"})
    assert response.status_code == 200
    data = response.json()
    assert data["action"] in {"buy", "hold"}

    response = client.get("/database/trades?limit=10&offset=0")
    assert response.status_code == 200
    trades = response.json()
    assert trades
    assert trades[0]["symbol"] == "AAPL"
