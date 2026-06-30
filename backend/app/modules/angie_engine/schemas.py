from datetime import datetime

from pydantic import BaseModel, Field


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
    rsi: float | None = None
    atr_pct: float | None = None
    volatility_pct: float | None = None
    minute_volume: float | None = None
    vwap_premium_pct: float | None = None


class AutopilotStartRequest(BaseModel):
    symbols: list[str] = Field(default_factory=list)
    symbol_source: str = "broker"
    monitoring_mode: str = "active_first"
    interval_seconds: int = 30
    horizon: str = "intraday"
    lookback_points: int = 2


class AutopilotSymbolResult(BaseModel):
    symbol: str
    action: str
    confidence: float = 0.0
    price: float | None = None
    reason: str | None = None
    rsi: float | None = None
    atr_pct: float | None = None
    volatility_pct: float | None = None
    minute_volume: float | None = None
    vwap_premium_pct: float | None = None


class AutopilotStatusResponse(BaseModel):
    running: bool
    symbols: list[str] = Field(default_factory=list)
    symbol_source: str = "broker"
    monitoring_mode: str = "active_first"
    interval_seconds: int = 30
    horizon: str = "intraday"
    lookback_points: int = 2
    last_run_at: datetime | None = None
    last_error: str | None = None
    iteration_count: int = 0
    last_results: list[AutopilotSymbolResult] = Field(default_factory=list)


class AutopilotReadinessResponse(BaseModel):
    ready: bool
    db_connected: bool
    settings_exists: bool
    ib_enabled: bool
    ib_connected: bool | None = None
    blockers: list[str] = Field(default_factory=list)


class MarketScanResult(BaseModel):
    symbol: str
    action: str
    confidence: float
    price: float | None = None
    change_pct: float | None = None
    reason: str | None = None
    rsi: float | None = None
    atr_pct: float | None = None
    volatility_pct: float | None = None


class MarketScanResponse(BaseModel):
    results: list[MarketScanResult]
    scanned: int
    top_n: int
    errors: int
