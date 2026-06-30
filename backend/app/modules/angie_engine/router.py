from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.angie_engine.autopilot import autopilot_service
from app.modules.angie_engine.schemas import (
    AutopilotReadinessResponse,
    AutopilotStartRequest,
    AutopilotStatusResponse,
    MarketScanResponse,
    SignalRequest,
    SignalResponse,
)
from app.modules.database.connection import SessionLocal
from app.modules.angie_engine.service import AngieEngineService
from app.modules.database.connection import get_db
from app.modules.database.service import DatabaseService
from app.modules.monitoring.service import monitoring_service
from app.modules.order_executor.ib_client import check_ib_connection

router = APIRouter()
service = AngieEngineService()


def _evaluate_autopilot_readiness() -> AutopilotReadinessResponse:
    db_connected = DatabaseService().health().status == "connected"

    settings_exists = False
    if db_connected:
        db = SessionLocal()
        try:
            settings_exists = DatabaseService().get_latest_settings(db) is not None
        except SQLAlchemyError:
            db_connected = False
            settings_exists = False
        finally:
            db.close()

    cfg = get_settings()
    ib_enabled = bool(cfg.ib_enabled)
    ib_connected = None
    if ib_enabled:
        try:
            ib_connected = bool(check_ib_connection())
        except Exception:
            ib_connected = False

    blockers: list[str] = []
    if not db_connected:
        blockers.append("database_unavailable")
    if not settings_exists:
        blockers.append("settings_missing")
    if ib_enabled and not ib_connected:
        blockers.append("ibkr_unavailable")

    return AutopilotReadinessResponse(
        ready=not blockers,
        db_connected=db_connected,
        settings_exists=settings_exists,
        ib_enabled=ib_enabled,
        ib_connected=ib_connected,
        blockers=blockers,
    )


def _ensure_autopilot_readiness() -> None:
    readiness = _evaluate_autopilot_readiness()
    if not readiness.ready:
        monitoring_service.increment("autopilot.readiness_fail_total")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "message": "Autopilot readiness check failed.",
                "readiness": readiness.model_dump(),
            },
        )
    monitoring_service.increment("autopilot.readiness_ok_total")


@router.post("/signal", response_model=SignalResponse)
def create_signal(payload: SignalRequest, db: Session = Depends(get_db)) -> SignalResponse:
    return service.process_signal(db, payload)


@router.get("/market-scan", response_model=MarketScanResponse)
def market_scan(
    top_n: int = Query(default=10, ge=1, le=50),
    horizon: str = Query(default="intraday"),
    only_actionable: bool = Query(default=True),
) -> MarketScanResponse:
    return service.market_scan(top_n=top_n, horizon=horizon, only_actionable=only_actionable)


@router.get("/autopilot/status", response_model=AutopilotStatusResponse)
def get_autopilot_status() -> AutopilotStatusResponse:
    return autopilot_service.status()


@router.get("/autopilot/readiness", response_model=AutopilotReadinessResponse)
def get_autopilot_readiness() -> AutopilotReadinessResponse:
    return _evaluate_autopilot_readiness()


@router.post("/autopilot/start", response_model=AutopilotStatusResponse)
def start_autopilot(payload: AutopilotStartRequest) -> AutopilotStatusResponse:
    _ensure_autopilot_readiness()
    return autopilot_service.start(payload)


@router.post("/autopilot/stop", response_model=AutopilotStatusResponse)
def stop_autopilot() -> AutopilotStatusResponse:
    return autopilot_service.stop()


@router.post("/autopilot/run-once", response_model=AutopilotStatusResponse)
def run_autopilot_once(payload: AutopilotStartRequest) -> AutopilotStatusResponse:
    _ensure_autopilot_readiness()
    return autopilot_service.run_once(payload)
