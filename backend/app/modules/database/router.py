from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.modules.database.connection import get_db
from app.modules.database.service import DatabaseService
from app.modules.database.schemas import (
    SettingCreate,
    SettingRead,
    SettingUpdate,
    SignalRead,
    TradeCreate,
    TradeRead,
    TradeUpdate,
)

router = APIRouter()
service = DatabaseService()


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
    return service.list_trades(db, limit=limit, offset=offset)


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
