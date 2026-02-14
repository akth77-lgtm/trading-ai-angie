from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.modules.database.connection import get_db
from app.modules.market_data.service import MarketDataService
from app.modules.market_data.schemas import MarketSnapshotCreate, MarketSnapshotRead

router = APIRouter()
service = MarketDataService()


@router.get("/snapshot/{symbol}", response_model=MarketSnapshotRead)
def get_snapshot(symbol: str, db: Session = Depends(get_db)) -> MarketSnapshotRead:
    snapshot = service.get_latest_snapshot(db, symbol)
    if not snapshot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found")
    return snapshot


@router.get("/history/{symbol}", response_model=list[MarketSnapshotRead])
def get_history(
    symbol: str,
    limit: int = 200,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[MarketSnapshotRead]:
    return service.list_history(db, symbol, limit=limit, offset=offset)


@router.post("/snapshot", response_model=MarketSnapshotRead, status_code=status.HTTP_201_CREATED)
def create_snapshot(
    payload: MarketSnapshotCreate,
    db: Session = Depends(get_db),
) -> MarketSnapshotRead:
    return service.create_snapshot(db, payload)
