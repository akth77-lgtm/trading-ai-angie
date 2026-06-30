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


class LiveMarketSnapshotRead(BaseModel):
    symbol: str
    price: float
    timestamp: datetime
    source: str
    saved: bool
    saved_id: int | None = None


class CompanyProfileRead(BaseModel):
    symbol: str
    name: str
    exchange: str | None = None
    status: str | None = None
    source: str = "ibkr"


class BrokerActivityRead(BaseModel):
    symbol: str
    rank: int
    activity_pct: float
    volume: float | None = None
    relative_volume: float | None = None
    source: str = "ibkr_scanner"


class DashboardQuoteRead(BaseModel):
    symbol: str
    company_name: str
    current_price: float
    source: str
    timestamp: datetime
    activity_pct: float = 0.0
    is_most_active: bool = False
    is_sharia: bool = False
