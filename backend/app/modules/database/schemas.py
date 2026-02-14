from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ConnectionStatus(BaseModel):
    status: str


class TradeCreate(BaseModel):
    symbol: str
    side: str
    entry_price: float
    qty: float
    status: str
    exit_price: float | None = None
    stop_loss: float | None = None
    trailing_stop: float | None = None
    closed_at: datetime | None = None


class TradeUpdate(BaseModel):
    symbol: str | None = None
    side: str | None = None
    entry_price: float | None = None
    qty: float | None = None
    status: str | None = None
    exit_price: float | None = None
    stop_loss: float | None = None
    trailing_stop: float | None = None
    closed_at: datetime | None = None


class TradeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    side: str
    entry_price: float
    qty: float
    status: str
    exit_price: float | None
    stop_loss: float | None
    trailing_stop: float | None
    created_at: datetime
    closed_at: datetime | None


class SettingCreate(BaseModel):
    jump_threshold: float
    stop_loss_pct: float
    trailing_pct: float
    max_positions: int
    base_order_qty: float = 1.0
    max_position_qty: float = 10.0


class SettingUpdate(BaseModel):
    jump_threshold: float | None = None
    stop_loss_pct: float | None = None
    trailing_pct: float | None = None
    max_positions: int | None = None
    base_order_qty: float | None = None
    max_position_qty: float | None = None


class SettingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    jump_threshold: float
    stop_loss_pct: float
    trailing_pct: float
    max_positions: int
    base_order_qty: float
    max_position_qty: float
    updated_at: datetime


class SignalCreate(BaseModel):
    symbol: str
    horizon: str
    action: str
    confidence: float
    price: float | None = None
    change_pct: float | None = None
    reason: str | None = None


class SignalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    horizon: str
    action: str
    confidence: float
    price: float | None
    change_pct: float | None
    reason: str | None
    created_at: datetime
