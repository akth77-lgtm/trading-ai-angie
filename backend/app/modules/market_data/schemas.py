from datetime import datetime

from pydantic import BaseModel, ConfigDict


class MarketSnapshot(BaseModel):
    symbol: str
    price: float
    timestamp: datetime


class MarketSnapshotCreate(BaseModel):
    symbol: str
    price: float
    timestamp: datetime


class MarketSnapshotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    price: float
    timestamp: datetime
