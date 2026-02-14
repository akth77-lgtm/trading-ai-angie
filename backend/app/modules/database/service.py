from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.database.connection import engine
from app.modules.database.models import Setting, Signal, Trade
from app.modules.database.schemas import (
    ConnectionStatus,
    SettingCreate,
    SettingUpdate,
    SignalCreate,
    TradeCreate,
    TradeUpdate,
)


class DatabaseService:
    def health(self) -> ConnectionStatus:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return ConnectionStatus(status="connected")
        except SQLAlchemyError:
            return ConnectionStatus(status="disconnected")

    def list_trades(self, db: Session, limit: int, offset: int) -> list[Trade]:
        statement = select(Trade).order_by(Trade.created_at.desc()).limit(limit).offset(offset)
        return list(db.scalars(statement))

    def get_trade(self, db: Session, trade_id: int) -> Trade | None:
        return db.get(Trade, trade_id)

    def get_open_trade_by_symbol(self, db: Session, symbol: str) -> Trade | None:
        statement = (
            select(Trade)
            .where(Trade.symbol == symbol, Trade.status == "open")
            .order_by(Trade.created_at.desc(), Trade.id.desc())
            .limit(1)
        )
        return db.scalar(statement)

    def create_trade(self, db: Session, payload: TradeCreate) -> Trade:
        trade = Trade(**payload.model_dump())
        db.add(trade)
        db.commit()
        db.refresh(trade)
        return trade

    def update_trade(self, db: Session, trade: Trade, payload: TradeUpdate) -> Trade:
        updates = payload.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(trade, key, value)
        db.commit()
        db.refresh(trade)
        return trade

    def close_trade(self, db: Session, trade: Trade, exit_price: float | None) -> Trade:
        trade.status = "closed"
        trade.exit_price = exit_price
        trade.closed_at = trade.closed_at or datetime.utcnow()
        db.commit()
        db.refresh(trade)
        return trade

    def get_latest_settings(self, db: Session) -> Setting | None:
        statement = select(Setting).order_by(Setting.updated_at.desc(), Setting.id.desc()).limit(1)
        return db.scalar(statement)

    def create_settings(self, db: Session, payload: SettingCreate) -> Setting:
        settings = Setting(**payload.model_dump())
        db.add(settings)
        db.commit()
        db.refresh(settings)
        return settings

    def update_settings(self, db: Session, settings: Setting, payload: SettingUpdate) -> Setting:
        updates = payload.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(settings, key, value)
        db.commit()
        db.refresh(settings)
        return settings

    def list_signals(self, db: Session, limit: int, offset: int) -> list[Signal]:
        statement = select(Signal).order_by(Signal.created_at.desc(), Signal.id.desc()).limit(limit).offset(offset)
        return list(db.scalars(statement))

    def create_signal(self, db: Session, payload: SignalCreate) -> Signal:
        signal = Signal(**payload.model_dump())
        db.add(signal)
        db.commit()
        db.refresh(signal)
        return signal
