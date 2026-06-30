from types import SimpleNamespace

from sqlalchemy import text


BASE_AUTOPILOT_PAYLOAD = {
    "symbols": ["AAPL"],
    "symbol_source": "manual",
    "monitoring_mode": "active_first",
    "interval_seconds": 30,
    "horizon": "intraday",
    "lookback_points": 2,
}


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


def test_autopilot_start_blocked_when_settings_missing(client, monkeypatch) -> None:
    from app.modules.angie_engine import router as angie_router
    from app.modules.database.connection import SessionLocal
    from app.modules.database.models import Setting

    with SessionLocal() as db:
        db.query(Setting).delete()
        db.commit()

    monkeypatch.setattr(angie_router, "check_ib_connection", lambda: True)

    readiness_response = client.get("/angie-engine/autopilot/readiness")
    assert readiness_response.status_code == 200
    readiness = readiness_response.json()
    assert readiness["ready"] is False
    assert "settings_missing" in readiness["blockers"]

    start_response = client.post("/angie-engine/autopilot/start", json=BASE_AUTOPILOT_PAYLOAD)
    assert start_response.status_code == 503
    detail = start_response.json()["detail"]
    assert detail["readiness"]["ready"] is False
    assert "settings_missing" in detail["readiness"]["blockers"]


def test_autopilot_start_allowed_when_readiness_ok(client, monkeypatch) -> None:
    from app.modules.angie_engine import router as angie_router
    from app.modules.angie_engine.schemas import AutopilotStatusResponse

    seed_settings(client)

    monkeypatch.setattr(angie_router, "check_ib_connection", lambda: True)
    monkeypatch.setattr(
        angie_router.autopilot_service,
        "start",
        lambda payload: AutopilotStatusResponse(
            running=True,
            symbols=["AAPL"],
            symbol_source="manual",
            monitoring_mode="active_first",
            interval_seconds=30,
            horizon="intraday",
            lookback_points=2,
            last_run_at=None,
            last_error=None,
            iteration_count=0,
            last_results=[],
        ),
    )

    readiness_response = client.get("/angie-engine/autopilot/readiness")
    assert readiness_response.status_code == 200
    readiness = readiness_response.json()
    assert readiness["ready"] is True

    start_response = client.post("/angie-engine/autopilot/start", json=BASE_AUTOPILOT_PAYLOAD)
    assert start_response.status_code == 200
    payload = start_response.json()
    assert payload["running"] is True
    assert payload["symbol_source"] == "manual"


def test_autopilot_readiness_handles_missing_settings_table(client, monkeypatch) -> None:
    from app.modules.angie_engine import router as angie_router
    from app.modules.database.connection import SessionLocal
    from app.modules.database.models import Base, Setting

    monkeypatch.setattr(angie_router, "check_ib_connection", lambda: True)

    with SessionLocal() as db:
        Setting.__table__.drop(bind=db.bind, checkfirst=True)

    readiness_response = client.get("/angie-engine/autopilot/readiness")
    assert readiness_response.status_code == 200
    readiness = readiness_response.json()
    assert readiness["ready"] is False
    assert readiness["db_connected"] is True
    assert readiness["settings_exists"] is False
    assert "settings_missing" in readiness["blockers"]
