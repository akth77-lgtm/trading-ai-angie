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
    trailing_high: float | None = None
    broker_order_id: str | None = None
    entry_execution_id: str | None = None
    exit_execution_id: str | None = None
    source: str = "system"
    created_at: datetime | None = None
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
    trailing_high: float | None = None
    broker_order_id: str | None = None
    entry_execution_id: str | None = None
    exit_execution_id: str | None = None
    source: str | None = None
    created_at: datetime | None = None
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
    trailing_high: float | None
    broker_order_id: str | None
    entry_execution_id: str | None
    exit_execution_id: str | None
    source: str
    created_at: datetime
    closed_at: datetime | None

    # إرجاع الكمية كعدد صحيح دائمًا
    def model_dump(self, *args, **kwargs):
        data = super().model_dump(*args, **kwargs)
        if "qty" in data:
            data["qty"] = int(data["qty"])
        return data


class TradeSummaryRead(BaseModel):
    total_trades: int
    closed_trades: int
    win_rate: float
    profit_loss: float
    active_positions: int


class TradeLearningReasonStat(BaseModel):
    reason: str
    trades: int
    win_rate: float
    avg_pnl: float


class TradeLearningSymbolStat(BaseModel):
    symbol: str
    trades: int
    win_rate: float
    avg_pnl: float
    avg_pnl_pct: float


class TradeLearningSummaryRead(BaseModel):
    total_records: int
    closed_records: int
    profitable_records: int
    losing_records: int
    avg_pnl: float
    avg_pnl_pct: float
    best_entry_reason: str | None
    worst_entry_reason: str | None
    by_entry_reason: list[TradeLearningReasonStat]
    by_symbol: list[TradeLearningSymbolStat]


class SettingCreate(BaseModel):
    jump_threshold: float
    stop_loss_pct: float
    trailing_pct: float
    max_positions: int
    base_order_qty: float = 1.0
    max_position_qty: float = 10.0
    autopilot_symbols: str | None = None
    autopilot_monitoring_mode: str | None = "active_first"
    autopilot_interval_seconds: int | None = None
    autopilot_horizon: str | None = None
    autopilot_lookback_points: int | None = None
    filter_require_above_sma50: bool | None = True
    filter_max_drop_pct: float | None = 0.05
    filter_min_volume: float | None = 25000.0
    filter_max_spread_pct: float | None = 0.015
    risk_time_stop_minutes: int | None = 240
    trading_allow_after_hours: bool | None = False
    trading_after_hours_allowlist: str | None = None
    sharia_filter_enabled: bool | None = True
    sharia_unknown_mode: str | None = "warn"
    sharia_compliant_symbols: str | None = None
    sharia_non_compliant_riba_symbols: str | None = None
    sharia_non_compliant_alcohol_symbols: str | None = None
    sharia_non_compliant_pork_symbols: str | None = None
    sharia_use_financial_screener: bool | None = True
    sharia_debt_equity_max: float | None = 0.33
    sharia_interest_sales_max: float | None = 0.05
    sharia_receivables_market_cap_max: float | None = 0.33


class SettingUpdate(BaseModel):
    jump_threshold: float | None = None
    stop_loss_pct: float | None = None
    trailing_pct: float | None = None
    max_positions: int | None = None
    base_order_qty: float | None = None
    max_position_qty: float | None = None
    autopilot_symbols: str | None = None
    autopilot_monitoring_mode: str | None = None
    autopilot_interval_seconds: int | None = None
    autopilot_horizon: str | None = None
    autopilot_lookback_points: int | None = None
    filter_require_above_sma50: bool | None = None
    filter_max_drop_pct: float | None = None
    filter_min_volume: float | None = None
    filter_max_spread_pct: float | None = None
    risk_time_stop_minutes: int | None = None
    trading_allow_after_hours: bool | None = None
    trading_after_hours_allowlist: str | None = None
    sharia_filter_enabled: bool | None = None
    sharia_unknown_mode: str | None = None
    sharia_compliant_symbols: str | None = None
    sharia_non_compliant_riba_symbols: str | None = None
    sharia_non_compliant_alcohol_symbols: str | None = None
    sharia_non_compliant_pork_symbols: str | None = None
    sharia_use_financial_screener: bool | None = None
    sharia_debt_equity_max: float | None = None
    sharia_interest_sales_max: float | None = None
    sharia_receivables_market_cap_max: float | None = None


class SettingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    jump_threshold: float
    stop_loss_pct: float
    trailing_pct: float
    max_positions: int
    base_order_qty: float
    max_position_qty: float
    autopilot_symbols: str | None
    autopilot_monitoring_mode: str | None
    autopilot_interval_seconds: int | None
    autopilot_horizon: str | None
    autopilot_lookback_points: int | None
    filter_require_above_sma50: bool | None
    filter_max_drop_pct: float | None
    filter_min_volume: float | None
    filter_max_spread_pct: float | None
    risk_time_stop_minutes: int | None
    trading_allow_after_hours: bool | None
    trading_after_hours_allowlist: str | None
    sharia_filter_enabled: bool | None
    sharia_unknown_mode: str | None
    sharia_compliant_symbols: str | None
    sharia_non_compliant_riba_symbols: str | None
    sharia_non_compliant_alcohol_symbols: str | None
    sharia_non_compliant_pork_symbols: str | None
    sharia_use_financial_screener: bool | None
    sharia_debt_equity_max: float | None
    sharia_interest_sales_max: float | None
    sharia_receivables_market_cap_max: float | None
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


class AngieLogCreate(BaseModel):
    level: str = "info"
    event_type: str
    symbol: str | None = None
    message: str
    details: str | None = None
    created_at: datetime | None = None


class AngieLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    level: str
    event_type: str
    symbol: str | None
    message: str
    details: str | None
    created_at: datetime


class ShariaScreeningProfileUpsert(BaseModel):
    symbol: str
    company_name: str | None = None
    sector: str | None = None
    compliance_status: str | None = "compliant"
    debt_equity: float | None = None
    interest_sales: float | None = None
    receivables_market_cap: float | None = None
    source_url: str | None = None
    last_synced_at: datetime | None = None
    source: str | None = None
    notes: str | None = None


class ShariaScreeningProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    company_name: str | None
    sector: str | None
    compliance_status: str | None
    debt_equity: float | None
    interest_sales: float | None
    receivables_market_cap: float | None
    source_url: str | None
    last_synced_at: datetime | None
    source: str | None
    notes: str | None
    updated_at: datetime


class ShariaScreeningSyncResponse(BaseModel):
    source_url: str
    synced: int
    symbols: list[str]
