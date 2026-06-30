from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.modules.database.connection import get_db
from app.modules.database.service import DatabaseService
from app.modules.database.schemas import (
    AngieLogRead,
    SettingCreate,
    SettingRead,
    SettingUpdate,
    ShariaScreeningProfileRead,
    ShariaScreeningSyncResponse,
    ShariaScreeningProfileUpsert,
    SignalRead,
    TradeCreate,
    TradeLearningSummaryRead,
    TradeRead,
    TradeSummaryRead,
    TradeUpdate,
)

router = APIRouter()
service = DatabaseService()


def _sync_ibkr_trades(db: Session) -> None:
    from app.modules.order_executor.service import OrderExecutorService

    try:
        executions = OrderExecutorService().list_executions()
        service.sync_broker_executions(db, executions)
    except Exception:
        pass


@router.get("/health")
def database_health() -> dict:
    response = service.health()
    return response.model_dump()


@router.get("/trades", response_model=list[TradeRead])
def list_trades(
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[TradeRead]:
    _sync_ibkr_trades(db)
    return service.list_trades(db, limit=limit, offset=offset)


@router.get("/trades/summary", response_model=TradeSummaryRead)
def get_trade_summary(db: Session = Depends(get_db)) -> TradeSummaryRead:
    _sync_ibkr_trades(db)
    return TradeSummaryRead(**service.get_trade_summary(db))


@router.get("/trades/learning-summary", response_model=TradeLearningSummaryRead)
def get_trade_learning_summary(db: Session = Depends(get_db)) -> TradeLearningSummaryRead:
    _sync_ibkr_trades(db)
    return TradeLearningSummaryRead(**service.get_trade_learning_summary(db))


@router.get("/trades/{trade_id}", response_model=TradeRead)
def get_trade(trade_id: int, db: Session = Depends(get_db)) -> TradeRead:
    trade = service.get_trade(db, trade_id=trade_id)
    if not trade:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trade not found")
    return trade


@router.post("/trades", response_model=TradeRead, status_code=status.HTTP_201_CREATED)
def create_trade(payload: TradeCreate, db: Session = Depends(get_db)) -> TradeRead:
    return service.create_trade(db, payload)


@router.patch("/trades/{trade_id}", response_model=TradeRead)
def update_trade(
    trade_id: int,
    payload: TradeUpdate,
    db: Session = Depends(get_db),
) -> TradeRead:
    trade = service.get_trade(db, trade_id=trade_id)
    if not trade:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trade not found")
    return service.update_trade(db, trade, payload)


@router.get("/settings/current", response_model=SettingRead)
def get_settings(db: Session = Depends(get_db)) -> SettingRead:
    settings = service.get_latest_settings(db)
    if not settings:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Settings not found")
    return settings


@router.put("/settings/current", response_model=SettingRead)
def upsert_settings(payload: SettingCreate, db: Session = Depends(get_db)) -> SettingRead:
    settings = service.get_latest_settings(db)
    if not settings:
        return service.create_settings(db, payload)
    return service.update_settings(db, settings, SettingUpdate(**payload.model_dump()))


@router.get("/signals", response_model=list[SignalRead])
def list_signals(
    limit: int = 100,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[SignalRead]:
    return service.list_signals(db, limit=limit, offset=offset)


@router.get("/angie-logs", response_model=list[AngieLogRead])
def list_angie_logs(
    limit: int = 200,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[AngieLogRead]:
    return service.list_angie_logs(db, limit=limit, offset=offset)


@router.get("/sharia-screening", response_model=list[ShariaScreeningProfileRead])
def list_sharia_screening_profiles(
    limit: int = 200,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[ShariaScreeningProfileRead]:
    return service.list_sharia_profiles(db, limit=limit, offset=offset)


@router.get("/sharia-screening/{symbol}", response_model=ShariaScreeningProfileRead)
def get_sharia_screening_profile(symbol: str, db: Session = Depends(get_db)) -> ShariaScreeningProfileRead:
    profile = service.get_sharia_profile_by_symbol(db, symbol)
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sharia screening profile not found")
    return profile


@router.put("/sharia-screening/{symbol}", response_model=ShariaScreeningProfileRead)
def upsert_sharia_screening_profile(symbol: str, payload: ShariaScreeningProfileUpsert, db: Session = Depends(get_db)) -> ShariaScreeningProfileRead:
    normalized_payload = payload.model_copy(update={"symbol": symbol})
    return service.upsert_sharia_profile(db, normalized_payload)


@router.delete("/sharia-screening/{symbol}", status_code=status.HTTP_204_NO_CONTENT)
def delete_sharia_screening_profile(symbol: str, db: Session = Depends(get_db)) -> None:
    deleted = service.delete_sharia_profile(db, symbol)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sharia screening profile not found")


@router.post("/sharia-screening/sync/halalsignalz", response_model=ShariaScreeningSyncResponse)
def sync_sharia_screening_from_halalsignalz(url: str | None = None, db: Session = Depends(get_db)) -> ShariaScreeningSyncResponse:
    return ShariaScreeningSyncResponse(**service.sync_sharia_profiles_from_halalsignalz(db, source_url=url))
