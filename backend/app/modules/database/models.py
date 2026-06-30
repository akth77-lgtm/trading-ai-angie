from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Trade(Base):
    __tablename__ = "trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    side: Mapped[str] = mapped_column(String(8))
    entry_price: Mapped[float] = mapped_column(Float)
    exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    stop_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    trailing_stop: Mapped[float | None] = mapped_column(Float, nullable=True)
    trailing_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    qty: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(16), index=True)
    broker_order_id: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    entry_execution_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    exit_execution_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Setting(Base):
    __tablename__ = "settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    jump_threshold: Mapped[float] = mapped_column(Float)
    stop_loss_pct: Mapped[float] = mapped_column(Float)
    trailing_pct: Mapped[float] = mapped_column(Float)
    max_positions: Mapped[int] = mapped_column(Integer)
    base_order_qty: Mapped[float] = mapped_column(Float, default=1.0)
    max_position_qty: Mapped[float] = mapped_column(Float, default=10.0)
    autopilot_symbols: Mapped[str | None] = mapped_column(String(512), nullable=True)
    autopilot_monitoring_mode: Mapped[str | None] = mapped_column(String(32), nullable=True, default="active_first")
    autopilot_interval_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True, default=30)
    autopilot_horizon: Mapped[str | None] = mapped_column(String(32), nullable=True, default="intraday")
    autopilot_lookback_points: Mapped[int | None] = mapped_column(Integer, nullable=True, default=2)
    filter_require_above_sma50: Mapped[bool | None] = mapped_column(nullable=True, default=True)
    filter_max_drop_pct: Mapped[float | None] = mapped_column(Float, nullable=True, default=0.05)
    filter_min_volume: Mapped[float | None] = mapped_column(Float, nullable=True, default=25000.0)
    filter_max_spread_pct: Mapped[float | None] = mapped_column(Float, nullable=True, default=0.015)
    risk_time_stop_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True, default=240)
    trading_allow_after_hours: Mapped[bool | None] = mapped_column(nullable=True, default=False)
    trading_after_hours_allowlist: Mapped[str | None] = mapped_column(String(512), nullable=True)
    sharia_filter_enabled: Mapped[bool | None] = mapped_column(nullable=True, default=True)
    sharia_unknown_mode: Mapped[str | None] = mapped_column(String(16), nullable=True, default="warn")
    sharia_compliant_symbols: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    sharia_non_compliant_riba_symbols: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    sharia_non_compliant_alcohol_symbols: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    sharia_non_compliant_pork_symbols: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    sharia_use_financial_screener: Mapped[bool | None] = mapped_column(nullable=True, default=True)
    sharia_debt_equity_max: Mapped[float | None] = mapped_column(Float, nullable=True, default=0.33)
    sharia_interest_sales_max: Mapped[float | None] = mapped_column(Float, nullable=True, default=0.05)
    sharia_receivables_market_cap_max: Mapped[float | None] = mapped_column(Float, nullable=True, default=0.33)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class MarketPrice(Base):
    __tablename__ = "market_prices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    price: Mapped[float] = mapped_column(Float)
    timestamp: Mapped[datetime] = mapped_column(DateTime, index=True)


class Signal(Base):
    __tablename__ = "signals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    horizon: Mapped[str] = mapped_column(String(16), index=True)
    action: Mapped[str] = mapped_column(String(8))
    confidence: Mapped[float] = mapped_column(Float)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    change_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class TradeLearningRecord(Base):
    __tablename__ = "trade_learning_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trade_id: Mapped[int] = mapped_column(Integer, index=True, unique=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True)
    source: Mapped[str] = mapped_column(String(16), default="system")
    horizon: Mapped[str | None] = mapped_column(String(32), nullable=True)
    entry_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    exit_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    entry_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    exit_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    entry_change_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    exit_change_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    entry_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    exit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    qty: Mapped[float | None] = mapped_column(Float, nullable=True)
    pnl: Mapped[float | None] = mapped_column(Float, nullable=True)
    pnl_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    hold_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)
    open_positions_at_entry: Mapped[int | None] = mapped_column(Integer, nullable=True)
    open_positions_at_exit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class AngieLog(Base):
    __tablename__ = "angie_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    level: Mapped[str] = mapped_column(String(16), index=True, default="info")
    event_type: Mapped[str] = mapped_column(String(32), index=True)
    symbol: Mapped[str | None] = mapped_column(String(16), index=True, nullable=True)
    message: Mapped[str] = mapped_column(String(255))
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)


class ShariaScreeningProfile(Base):
    __tablename__ = "sharia_screening_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(16), index=True, unique=True)
    company_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    sector: Mapped[str | None] = mapped_column(String(128), nullable=True)
    compliance_status: Mapped[str | None] = mapped_column(String(32), nullable=True, default="compliant")
    debt_equity: Mapped[float | None] = mapped_column(Float, nullable=True)
    interest_sales: Mapped[float | None] = mapped_column(Float, nullable=True)
    receivables_market_cap: Mapped[float | None] = mapped_column(Float, nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
