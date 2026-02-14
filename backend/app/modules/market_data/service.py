from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.database.models import MarketPrice
from app.modules.market_data.schemas import MarketSnapshotCreate


class MarketDataService:
    def get_latest_snapshot(self, db: Session, symbol: str) -> MarketPrice | None:
        statement = (
            select(MarketPrice)
            .where(MarketPrice.symbol == symbol)
            .order_by(MarketPrice.timestamp.desc(), MarketPrice.id.desc())
            .limit(1)
        )
        return db.scalar(statement)

    def list_history(self, db: Session, symbol: str, limit: int, offset: int) -> list[MarketPrice]:
        statement = (
            select(MarketPrice)
            .where(MarketPrice.symbol == symbol)
            .order_by(MarketPrice.timestamp.desc(), MarketPrice.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(db.scalars(statement))

    def create_snapshot(self, db: Session, payload: MarketSnapshotCreate) -> MarketPrice:
        record = MarketPrice(**payload.model_dump())
        db.add(record)
        db.commit()
        db.refresh(record)
        return record
