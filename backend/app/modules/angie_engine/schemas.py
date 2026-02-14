from pydantic import BaseModel


class SignalRequest(BaseModel):
    symbol: str
    horizon: str
    lookback_points: int = 2


class SignalResponse(BaseModel):
    symbol: str
    action: str
    confidence: float
    price: float | None = None
    change_pct: float | None = None
    reason: str | None = None
