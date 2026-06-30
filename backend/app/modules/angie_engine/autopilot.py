from __future__ import annotations

from datetime import datetime, time, timezone
import json
import threading
from zoneinfo import ZoneInfo
from sqlalchemy import select

from app.core.config import get_settings
from app.modules.angie_engine.indicators import compute_atr_pct, compute_bollinger_bands, compute_rsi
from app.modules.angie_engine.schemas import (
    AutopilotStartRequest,
    AutopilotStatusResponse,
    AutopilotSymbolResult,
    SignalResponse,
)
from app.modules.angie_engine.service import AngieEngineService
from app.modules.database.connection import SessionLocal
from app.modules.database.models import MarketPrice, Trade
from app.modules.database.schemas import AngieLogCreate, SettingUpdate, SignalCreate, TradeCreate, TradeUpdate
from app.modules.market_data.schemas import MarketSnapshotCreate
from app.modules.market_data.service import MarketDataService
from app.modules.monitoring.service import monitoring_service
from app.modules.order_executor.schemas import OrderRequest
from app.modules.risk_manager.schemas import RiskCheckRequest

_DEFAULT_SYMBOLS = ["AAPL", "TSLA", "MSFT"]
_BROKER_SYMBOLS_SENTINEL = "__BROKER__"
_VOLATILITY_LOOKBACK_MIN = 6
_MIN_VOLATILITY_PCT = 0.002  # تخفيف بسيط: اعتبار تذبذب أقل (0.2%)
_DIP_TRIGGER_RATIO = 0.18    # تخفيف بسيط: حساسية أعلى للهبوط
_REBOUND_TRIGGER_RATIO = 0.20
_SMA_LOOKBACK_DAYS = 50
_DEFAULT_SHARP_DROP_BLOCK_PCT = 0.05
_DEFAULT_MIN_MINUTE_VOLUME = 15_000.0
_DEFAULT_MAX_SPREAD_PCT = 0.015
_DEFAULT_TIME_STOP_MINUTES = 240
_DEFAULT_TRAILING_PCT = 0.5
_MIN_PROFIT_BEFORE_REBOUND_SELL_PCT = 2.0
_DYNAMIC_TRAILING_LOW_ATR_MAX = 0.004
_DYNAMIC_TRAILING_MEDIUM_ATR_MAX = 0.008
_DYNAMIC_TRAILING_LOW_PCT = 0.5
_DYNAMIC_TRAILING_MEDIUM_PCT = 0.7
_DYNAMIC_TRAILING_HIGH_PCT = 1.0
_MIN_LOCKED_PROFIT_CENTS = 0.01
_LOCKED_PROFIT_FROM_PEAK_RATIO = 0.25
_DEFAULT_SHARIA_UNKNOWN_MODE = "warn"
_US_EASTERN = ZoneInfo("America/New_York")
_AFTER_HOURS_BUY_ALLOWLIST = {
    "SPY",
    "QQQ",
    "IWM",
    "NVDA",
    "TSLA",
    "AAPL",
    "MSFT",
    "AMZN",
    "META",
    "GOOGL",
}


class AngieAutopilotService:
    def __init__(self) -> None:
        self.engine_service = AngieEngineService()
        self.market_data_service = MarketDataService()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._lock = threading.Lock()
        self._trailing_high_by_trade_id: dict[int, float] = {}
        self._status = AutopilotStatusResponse(running=False)
        self._load_saved_settings()

    def _load_saved_settings(self) -> None:
        """Restore last autopilot config from DB on startup."""
        try:
            from app.modules.database.service import DatabaseService
            db = SessionLocal()
            try:
                saved = DatabaseService().get_latest_settings(db)
                if saved:
                    self._status.monitoring_mode = saved.autopilot_monitoring_mode or "active_first"
                    self._status.interval_seconds = saved.autopilot_interval_seconds or 30
                    self._status.horizon = saved.autopilot_horizon or "intraday"
                    self._status.lookback_points = saved.autopilot_lookback_points or 2
                    if saved.autopilot_symbols == _BROKER_SYMBOLS_SENTINEL:
                        self._status.symbol_source = "broker"
                        self._status.symbols = self.market_data_service.list_broker_symbols(limit=50)
                    elif saved.autopilot_symbols:
                        symbols = [s.strip().upper() for s in saved.autopilot_symbols.split(",") if s.strip()]
                        if symbols:
                            self._status.symbol_source = "manual"
                            self._status.symbols = symbols
            finally:
                db.close()
        except Exception:
            pass

    def _save_settings(self, symbol_source: str, monitoring_mode: str, symbols: list[str], interval: int, horizon: str, lookback: int) -> None:
        """Persist autopilot config into the settings row."""
        try:
            from app.modules.database.service import DatabaseService
            db = SessionLocal()
            try:
                svc = DatabaseService()
                row = svc.get_latest_settings(db)
                if row:
                    svc.update_settings(db, row, SettingUpdate(
                        autopilot_symbols=_BROKER_SYMBOLS_SENTINEL if symbol_source == "broker" else ",".join(symbols),
                        autopilot_monitoring_mode=monitoring_mode,
                        autopilot_interval_seconds=interval,
                        autopilot_horizon=horizon,
                        autopilot_lookback_points=lookback,
                    ))
            finally:
                db.close()
        except Exception:
            pass

    def status(self) -> AutopilotStatusResponse:
        with self._lock:
            return AutopilotStatusResponse(**self._status.model_dump())

    def start(self, payload: AutopilotStartRequest) -> AutopilotStatusResponse:
        symbol_source = "broker" if payload.symbol_source == "broker" else "manual"
        monitoring_mode = "general" if payload.monitoring_mode == "general" else "active_first"
        symbols = self._resolve_symbols(payload.symbols, symbol_source, monitoring_mode)
        interval = max(payload.interval_seconds, 5)
        horizon = payload.horizon
        lookback = max(payload.lookback_points, 2)
        self._save_settings(symbol_source, monitoring_mode, symbols, interval, horizon, lookback)
        with self._lock:
            if self._thread and self._thread.is_alive():
                self._status.symbol_source = symbol_source
                self._status.monitoring_mode = monitoring_mode
                self._status.symbols = symbols
                self._status.interval_seconds = interval
                self._status.horizon = horizon
                self._status.lookback_points = lookback
                return AutopilotStatusResponse(**self._status.model_dump())

            self._stop_event.clear()
            self._status = AutopilotStatusResponse(
                running=True,
                symbols=symbols,
                symbol_source=symbol_source,
                monitoring_mode=monitoring_mode,
                interval_seconds=interval,
                horizon=horizon,
                lookback_points=lookback,
                last_error=None,
                iteration_count=0,
                last_results=[],
            )
            self._thread = threading.Thread(target=self._run_loop, daemon=True, name="angie-autopilot")
            self._thread.start()
            return AutopilotStatusResponse(**self._status.model_dump())

    def stop(self) -> AutopilotStatusResponse:
        self._stop_event.set()
        with self._lock:
            self._status.running = False
            return AutopilotStatusResponse(**self._status.model_dump())

    def run_once(self, payload: AutopilotStartRequest) -> AutopilotStatusResponse:
        symbol_source = "broker" if payload.symbol_source == "broker" else "manual"
        monitoring_mode = "general" if payload.monitoring_mode == "general" else "active_first"
        symbols = self._resolve_symbols(payload.symbols, symbol_source, monitoring_mode)
        self._save_settings(symbol_source, monitoring_mode, symbols, max(payload.interval_seconds, 5), payload.horizon, max(payload.lookback_points, 2))
        with self._lock:
            self._status.symbol_source = symbol_source
            self._status.monitoring_mode = monitoring_mode
            self._status.symbols = symbols
            self._status.interval_seconds = max(payload.interval_seconds, 5)
            self._status.horizon = payload.horizon
            self._status.lookback_points = max(payload.lookback_points, 2)
        self._run_cycle()
        return self.status()

    @staticmethod
    def _resolve_dynamic_trailing_pct(atr_pct: float | None, fallback_pct: float) -> float:
        base_pct = max(float(fallback_pct or 0.0), 0.0)
        if atr_pct is None or float(atr_pct) <= 0:
            return base_pct

        atr_value = float(atr_pct)
        if atr_value <= _DYNAMIC_TRAILING_LOW_ATR_MAX:
            tier_pct = _DYNAMIC_TRAILING_LOW_PCT
        elif atr_value <= _DYNAMIC_TRAILING_MEDIUM_ATR_MAX:
            tier_pct = _DYNAMIC_TRAILING_MEDIUM_PCT
        else:
            tier_pct = _DYNAMIC_TRAILING_HIGH_PCT

        return max(base_pct, tier_pct)

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self._run_cycle()
            interval = self.status().interval_seconds
            self._stop_event.wait(interval)
        with self._lock:
            self._status.running = False

    @staticmethod
    def _resolve_effective_trailing_pct_for_entry(
        side: str | None,
        entry_price: float | None,
        trailing_high: float,
        configured_trailing_pct: float,
        min_locked_profit_cents: float = _MIN_LOCKED_PROFIT_CENTS,
        locked_profit_from_peak_ratio: float = _LOCKED_PROFIT_FROM_PEAK_RATIO,
    ) -> float:
        configured = max(float(configured_trailing_pct or 0.0), 0.0)
        if configured <= 0:
            return 0.0

        entry = float(entry_price or 0.0)
        if entry <= 0 or trailing_high <= 0:
            return configured

        lock_cents = max(float(min_locked_profit_cents or 0.0), 0.0)
        lock_ratio = min(max(float(locked_profit_from_peak_ratio or 0.0), 0.0), 1.0)
        side_value = str(side or "").lower()
        if side_value == "buy":
            # Keep trigger above entry and lock a dynamic slice of peak profit.
            profit_floor = entry
            if trailing_high > entry:
                run_up = trailing_high - entry
                dynamic_lock_cents = max(lock_cents, run_up * lock_ratio)
                profit_floor = min(trailing_high, entry + dynamic_lock_cents)
            cap_pct = max(((trailing_high - profit_floor) / trailing_high) * 100.0, 0.0)
            return min(configured, cap_pct)

        if side_value == "sell":
            # For short positions, keep trigger <= entry.
            cap_pct = max(((entry - trailing_high) / trailing_high) * 100.0, 0.0)
            return min(configured, cap_pct)

        return configured

    def _run_cycle(self) -> None:
        monitoring_service.increment("autopilot.cycles_total")
        current = self.status()
        symbols = self._prioritize_symbols(current.symbols, current.symbol_source, current.monitoring_mode)
        results: list[AutopilotSymbolResult] = []
        cycle_error = None

        if current.symbol_source == "broker":
            try:
                symbols = self._prioritize_symbols([], "broker", current.monitoring_mode)
            except Exception as exc:
                cycle_error = str(exc).strip() or repr(exc)
                symbols = []


        db = SessionLocal()
        try:
            try:
                self._log_event(
                    db,
                    event_type="cycle_start",
                    message="بدأت دورة Angie التلقائية.",
                    details={
                        "symbol_count": len(symbols),
                        "symbol_source": current.symbol_source,
                        "monitoring_mode": current.monitoring_mode,
                        "horizon": current.horizon,
                        "lookback_points": current.lookback_points,
                    },
                )

                # --- Stop Loss & Trailing Stop Logic ---
                from app.modules.database.service import DatabaseService
                db_service = DatabaseService()
                open_trades = db_service.list_open_trades(db)

                # Refresh open-position prices first so stop/trailing decisions use the latest quote,
                # even when the monitored symbol universe is large.
                for trade in open_trades:
                    symbol = str(trade.symbol or "").strip().upper()
                    if not symbol:
                        continue
                    try:
                        quote_context = self.market_data_service.get_live_quote_context(symbol)
                        self.market_data_service.create_snapshot(
                            db,
                            MarketSnapshotCreate(
                                symbol=symbol,
                                price=float(quote_context["price"]),
                                timestamp=quote_context["timestamp"],
                            ),
                        )
                    except Exception:
                        continue

                open_trade_ids = {int(trade.id) for trade in open_trades}
                stale_ids = [trade_id for trade_id in self._trailing_high_by_trade_id if trade_id not in open_trade_ids]
                for trade_id in stale_ids:
                    self._trailing_high_by_trade_id.pop(trade_id, None)
                for trade in open_trades:
                    if trade.entry_price is None:
                        continue

                    latest_price_obj = self.market_data_service.get_latest_snapshot(db, trade.symbol)
                    if not latest_price_obj:
                        continue
                    latest_price = latest_price_obj.price

                    # 1) Hard stop-loss: أغلق الصفقة فورًا عند كسر مستوى وقف الخسارة
                    if trade.stop_loss is not None:
                        if (trade.side or "").lower() == "buy" and latest_price <= float(trade.stop_loss):
                            closed_trade = db_service.close_trade(db, trade, latest_price)
                            self._trailing_high_by_trade_id.pop(int(trade.id), None)
                            db_service.upsert_trade_learning_record(
                                db,
                                closed_trade,
                                horizon=current.horizon,
                                exit_reason="hard_stop_loss_exit",
                                open_positions_at_exit=db_service.count_open_positions(db),
                            )
                            self._log_event(
                                db,
                                event_type="hard_stop_loss_exit",
                                symbol=trade.symbol,
                                message=f"تم تفعيل وقف الخسارة الثابت عند {latest_price}",
                                details={"reason": "hard_stop_loss_exit", "exit_price": latest_price, "stop_loss": float(trade.stop_loss)},
                            )
                            continue

                        if (trade.side or "").lower() == "sell" and latest_price >= float(trade.stop_loss):
                            closed_trade = db_service.close_trade(db, trade, latest_price)
                            self._trailing_high_by_trade_id.pop(int(trade.id), None)
                            db_service.upsert_trade_learning_record(
                                db,
                                closed_trade,
                                horizon=current.horizon,
                                exit_reason="hard_stop_loss_exit",
                                open_positions_at_exit=db_service.count_open_positions(db),
                            )
                            self._log_event(
                                db,
                                event_type="hard_stop_loss_exit",
                                symbol=trade.symbol,
                                message=f"تم تفعيل وقف الخسارة الثابت (مركز بيع) عند {latest_price}",
                                details={"reason": "hard_stop_loss_exit", "exit_price": latest_price, "stop_loss": float(trade.stop_loss)},
                            )
                            continue

                    # 2) Trailing stop: اترك الصفقة الرابحة تمتد، واغلقها عند ارتداد بنسبة التريلينغ
                    if trade.trailing_stop is not None:
                        trade_id = int(trade.id)
                        persisted_high = float(trade.trailing_high) if trade.trailing_high is not None else float(trade.entry_price)
                        cached_high = self._trailing_high_by_trade_id.get(trade_id)
                        trailing_high = max(persisted_high, float(cached_high)) if cached_high is not None else persisted_high
                        if latest_price > trailing_high:
                            previous_high = trailing_high
                            trailing_high = latest_price
                            self._trailing_high_by_trade_id[trade_id] = trailing_high
                            db_service.update_trade(
                                db,
                                trade,
                                TradeUpdate(trailing_high=trailing_high),
                            )
                            self._log_event(
                                db,
                                event_type="trailing_high_updated",
                                symbol=trade.symbol,
                                message=f"تم تحديث أعلى قمة للتريلينغ إلى {trailing_high}",
                                details={
                                    "trade_id": trade_id,
                                    "previous_high": previous_high,
                                    "new_high": trailing_high,
                                    "latest_price": latest_price,
                                    "trailing_stop_pct": float(trade.trailing_stop),
                                },
                            )

                        if trailing_high <= 0:
                            continue

                        drop_pct = ((trailing_high - latest_price) / trailing_high) * 100
                        configured_trailing_pct = float(trade.trailing_stop)
                        effective_trailing_pct = self._resolve_effective_trailing_pct_for_entry(
                            side=trade.side,
                            entry_price=trade.entry_price,
                            trailing_high=trailing_high,
                            configured_trailing_pct=configured_trailing_pct,
                        )

                        if effective_trailing_pct <= 0:
                            continue

                        if drop_pct >= effective_trailing_pct:
                            entry_price = float(trade.entry_price or 0.0)
                            side = (trade.side or "").lower()
                            min_locked_exit_price = entry_price
                            if side == "buy" and trailing_high > entry_price:
                                run_up = trailing_high - entry_price
                                dynamic_lock_cents = max(_MIN_LOCKED_PROFIT_CENTS, run_up * _LOCKED_PROFIT_FROM_PEAK_RATIO)
                                min_locked_exit_price = min(trailing_high, entry_price + dynamic_lock_cents)

                            would_close_below_locked_profit = (
                                (side == "buy" and latest_price < min_locked_exit_price)
                                or (side == "sell" and latest_price > entry_price)
                            )
                            if would_close_below_locked_profit:
                                self._log_event(
                                    db,
                                    level="warning",
                                    event_type="trailing_exit_blocked_below_profit_floor",
                                    symbol=trade.symbol,
                                    message="تم منع إغلاق التريلينغ لأن السعر الحالي أقل من الحد الأدنى للربح المقفل.",
                                    details={
                                        "reason": "trailing_profit_floor_guard",
                                        "entry_price": entry_price,
                                        "min_locked_exit_price": min_locked_exit_price,
                                        "locked_profit_from_peak_ratio": _LOCKED_PROFIT_FROM_PEAK_RATIO,
                                        "latest_price": latest_price,
                                        "trailing_high": trailing_high,
                                        "configured_trailing_stop_pct": configured_trailing_pct,
                                        "effective_trailing_stop_pct": effective_trailing_pct,
                                        "drop_pct": drop_pct,
                                        "side": side,
                                    },
                                )
                                continue

                            closed_trade = db_service.close_trade(db, trade, latest_price)
                            self._trailing_high_by_trade_id.pop(trade_id, None)
                            db_service.upsert_trade_learning_record(
                                db,
                                closed_trade,
                                horizon=current.horizon,
                                exit_reason="trailing_stop_exit",
                                open_positions_at_exit=db_service.count_open_positions(db),
                            )
                            self._log_event(
                                db,
                                event_type="trailing_stop_exit",
                                symbol=trade.symbol,
                                message=f"تم تفعيل وقف الخسارة المتحرك عند {latest_price} (أقصى قمة {trailing_high})",
                                details={
                                    "reason": "trailing_stop_exit",
                                    "exit_price": latest_price,
                                    "trailing_high": trailing_high,
                                    "configured_trailing_stop_pct": configured_trailing_pct,
                                    "effective_trailing_stop_pct": effective_trailing_pct,
                                },
                            )

                # --- End Stop Loss & Trailing Stop Logic ---

                for symbol in symbols:
                    try:
                        quote_context = self.market_data_service.get_live_quote_context(symbol)
                        price = float(quote_context["price"])
                        timestamp = quote_context["timestamp"]
                        self.market_data_service.create_snapshot(
                            db,
                            MarketSnapshotCreate(symbol=symbol.upper(), price=price, timestamp=timestamp),
                        )
                        self._ensure_symbol_history(db=db, symbol=symbol.upper(), lookback_points=current.lookback_points)
                        response = self._run_reversion_strategy(
                            db=db,
                            symbol=symbol.upper(),
                            horizon=current.horizon,
                            lookback_points=current.lookback_points,
                            quote_context=quote_context,
                        )
                        results.append(
                            AutopilotSymbolResult(
                                symbol=symbol.upper(),
                                action=response.action,
                                confidence=response.confidence,
                                price=response.price,
                                reason=response.reason,
                                rsi=response.rsi,
                                atr_pct=response.atr_pct,
                                volatility_pct=response.volatility_pct,
                                minute_volume=response.minute_volume,
                                vwap_premium_pct=response.vwap_premium_pct,
                            )
                        )
                        self._log_event(
                            db,
                            event_type="symbol_result",
                            symbol=symbol.upper(),
                            message=f"نتيجة الإشارة: {response.action} ({response.reason}).",
                            details={
                                "action": response.action,
                                "reason": response.reason,
                                "confidence": response.confidence,
                                "price": response.price,
                                "rsi": response.rsi,
                                "atr_pct": response.atr_pct,
                                "volatility_pct": response.volatility_pct,
                                "minute_volume": response.minute_volume,
                                "vwap_premium_pct": response.vwap_premium_pct,
                            },
                        )
                    except Exception as exc:
                        db.rollback()
                        results.append(
                            AutopilotSymbolResult(
                                symbol=symbol.upper(),
                                action="hold",
                                confidence=0.0,
                                reason=f"error:{type(exc).__name__}",
                            )
                        )
                        self._log_event(
                            db,
                            level="error",
                            event_type="symbol_error",
                            symbol=symbol.upper(),
                            message=f"فشلت معالجة السهم: {type(exc).__name__}",
                            details={"error": str(exc).strip() or repr(exc)},
                        )
                        cycle_error = str(exc).strip() or repr(exc)
                self._log_event(
                    db,
                    event_type="cycle_end",
                    message="اكتملت دورة Angie التلقائية.",
                    details={
                        "symbol_count": len(symbols),
                        "results_count": len(results),
                        "last_error": cycle_error,
                    },
                )
            except Exception as exc:
                db.rollback()
                cycle_error = str(exc).strip() or repr(exc)
                self._log_event(
                    db,
                    level="error",
                    event_type="cycle_error",
                    message=f"فشلت دورة Angie التلقائية: {type(exc).__name__}",
                    details={"error": cycle_error},
                )
        finally:
            db.close()

        with self._lock:
            self._status.symbols = symbols
            self._status.last_run_at = datetime.now(timezone.utc)
            self._status.last_error = cycle_error
            self._status.last_results = results
            self._status.iteration_count += 1

        if cycle_error:
            monitoring_service.increment("autopilot.cycles_error_total")

    def _run_reversion_strategy(
        self,
        db,
        symbol: str,
        horizon: str,
        lookback_points: int,
        quote_context: dict | None = None,
    ) -> SignalResponse:
        signal = self._build_reversion_signal(db, symbol, horizon, lookback_points, quote_context)
        guard_cfg = self._get_guard_config(db)
        sharia_cfg = self._get_sharia_config(db)

        self.engine_service.db_service.create_signal(
            db,
            SignalCreate(
                symbol=signal.symbol,
                horizon=horizon,
                action=signal.action,
                confidence=signal.confidence,
                price=signal.price,
                change_pct=signal.change_pct,
                reason=signal.reason,
            ),
        )

        if signal.action not in {"buy", "sell"}:
            return signal

        if signal.action == "buy":
            learning_guard = self.engine_service.db_service.get_trade_learning_guard(
                db,
                symbol=symbol,
                entry_reason=signal.reason,
            )
            if learning_guard["blocked"]:
                self._log_event(
                    db,
                    event_type="trade_blocked",
                    symbol=symbol,
                    message="تم منع الصفقة بناء على نتائج Angie السابقة.",
                    details={
                        "reason": "learning_guard_blocked",
                        "entry_reason": signal.reason,
                        "learning_scope": learning_guard["scope"],
                        "learning_trades": learning_guard["trades"],
                        "learning_win_rate": round(float(learning_guard["win_rate"]), 2),
                        "learning_avg_pnl": round(float(learning_guard["avg_pnl"]), 4),
                    },
                )
                return signal.model_copy(update={"action": "hold", "reason": "learning_guard_blocked"})

        open_trade = self.engine_service.db_service.get_open_trade_by_symbol(db, symbol)
        if signal.action == "sell" and not open_trade:
            self._log_event(
                db,
                event_type="trade_skip",
                symbol=symbol,
                message="تم تخطي البيع لعدم وجود صفقة مفتوحة.",
                details={"reason": "no_open_trade"},
            )
            return signal.model_copy(update={"action": "hold", "reason": "no_open_trade"})

        # Avoid early rebound exits once profit reached threshold; let trailing stop protect gains.
        if (
            signal.action == "sell"
            and open_trade
            and signal.reason == "rebound_exit"
            and open_trade.entry_price
            and signal.price
            and open_trade.entry_price > 0
        ):
            unrealized_profit_pct = ((float(signal.price) - float(open_trade.entry_price)) / float(open_trade.entry_price)) * 100.0
            if unrealized_profit_pct < _MIN_PROFIT_BEFORE_REBOUND_SELL_PCT:
                return signal.model_copy(update={"action": "hold", "reason": "hold_below_profit_target"})

            if unrealized_profit_pct >= _MIN_PROFIT_BEFORE_REBOUND_SELL_PCT:
                configured_trailing_pct = float(guard_cfg.get("trailing_pct", 0.0) or 0.0)
                trailing_pct = self._resolve_dynamic_trailing_pct(signal.atr_pct, configured_trailing_pct)
                if trailing_pct > 0 and (open_trade.trailing_stop is None or float(open_trade.trailing_stop) <= 0):
                    self.engine_service.db_service.update_trade(
                        db,
                        open_trade,
                        TradeUpdate(trailing_stop=trailing_pct),
                    )
                    self._log_event(
                        db,
                        event_type="trailing_activated",
                        symbol=symbol,
                        message="تم تفعيل الوقف المتحرك بعد تجاوز ربح 2%.",
                        details={
                            "entry_price": open_trade.entry_price,
                            "current_price": signal.price,
                            "profit_pct": round(unrealized_profit_pct, 4),
                            "atr_pct": signal.atr_pct,
                            "configured_trailing_pct": configured_trailing_pct,
                            "trailing_pct": trailing_pct,
                        },
                    )
                    return signal.model_copy(update={"action": "hold", "reason": "trailing_profit_lock"})

                if open_trade.trailing_stop is not None and float(open_trade.trailing_stop) > 0:
                    return signal.model_copy(update={"action": "hold", "reason": "trailing_active_hold"})

        if signal.action == "buy":
            sharia_status, sharia_reason = self._assess_sharia_status(symbol=symbol, sharia_cfg=sharia_cfg, db=db)
            if sharia_status == "blocked":
                self._log_event(
                    db,
                    event_type="trade_blocked",
                    symbol=symbol,
                    message="تم منع الصفقة بسبب سياسة الامتثال الشرعي.",
                    details={"reason": sharia_reason, "side": signal.action},
                )
                return signal.model_copy(update={"action": "hold", "reason": sharia_reason})
            if sharia_status == "warn":
                self._log_event(
                    db,
                    level="warning",
                    event_type="sharia_warning",
                    symbol=symbol,
                    message="تم السماح بالصفقة رغم أن التصنيف الشرعي غير معروف.",
                    details={"reason": sharia_reason, "side": signal.action},
                )

        if not self._can_trade_now(symbol=symbol, side=signal.action, guard_cfg=guard_cfg):
            self._log_event(
                db,
                event_type="trade_blocked",
                symbol=symbol,
                message="تم منع الصفقة لأنها خارج ساعات السوق.",
                details={"reason": "outside_market_hours", "side": signal.action},
            )
            return signal.model_copy(update={"action": "hold", "reason": "outside_market_hours"})

        try:
            acct = self.engine_service.order_service.get_account_summary()
            _available_funds = acct.available_funds
        except Exception:
            _available_funds = None
        requested_qty = 1.0
        if signal.action == "sell" and open_trade:
            requested_qty = float(open_trade.qty or 0.0)

        risk_check = self.engine_service.risk_service.evaluate(
            db,
            RiskCheckRequest(
                symbol=symbol,
                quantity=requested_qty,
                side=signal.action,
                price=signal.price,
                available_funds=_available_funds,
            ),
        )
        if not risk_check.allowed:
            self._log_event(
                db,
                event_type="trade_blocked",
                symbol=symbol,
                message="تم منع الصفقة بواسطة إدارة المخاطر.",
                details={"reason": risk_check.reason, "side": signal.action},
            )
            return signal.model_copy(update={"action": "hold", "reason": risk_check.reason})

        order_qty = risk_check.approved_quantity or 1.0

        # إعداد وقف الخسارة والثريلينغ بناءً على إعدادات Angie
        settings_row = self.engine_service.db_service.get_latest_settings(db)
        stop_loss_price = None
        trailing_pct = None
        stop_loss_pct = None
        if signal.action == "buy" and settings_row and signal.price is not None:
            if getattr(settings_row, "stop_loss_pct", 0) and settings_row.stop_loss_pct > 0:
                stop_loss_pct = float(settings_row.stop_loss_pct)
                stop_loss_price = float(signal.price) * (1.0 - stop_loss_pct / 100.0)
            if getattr(settings_row, "trailing_pct", 0) and settings_row.trailing_pct > 0:
                configured_trailing_pct = float(settings_row.trailing_pct)
                trailing_pct = self._resolve_dynamic_trailing_pct(signal.atr_pct, configured_trailing_pct)

        order_response = self.engine_service.order_service.place_order(
            OrderRequest(
                symbol=symbol,
                side=signal.action,
                quantity=order_qty,
                order_type="market",
                stop_loss=stop_loss_price,
                stop_loss_pct=stop_loss_pct,
                trailing_stop=trailing_pct,
                time_in_force="day",
            )
        )
        self._log_event(
            db,
            event_type="order_submitted",
            symbol=symbol,
            message=f"تم إرسال أمر {signal.action}.",
            details={
                "side": signal.action,
                "quantity": order_qty,
                "price": signal.price,
                "order_id": order_response.order_id,
                "broker_order_id": order_response.broker_order_id,
                "status": order_response.status,
            },
        )

        if signal.action == "buy":
            open_positions_before_entry = self.engine_service.db_service.count_open_positions(db)
            self.engine_service.db_service.create_trade(
                db,
                TradeCreate(
                    symbol=symbol,
                    side="buy",
                    entry_price=signal.price or 0.0,
                    qty=order_response.filled_qty,
                    stop_loss=stop_loss_price,
                    trailing_stop=trailing_pct,
                    trailing_high=signal.price or 0.0,
                    status="open",
                    broker_order_id=order_response.broker_order_id,
                ),
            )
            trade = self.engine_service.db_service.get_open_trade_by_symbol(db, symbol)
            if trade is not None:
                self._trailing_high_by_trade_id[int(trade.id)] = float(trade.entry_price or signal.price or 0.0)
                self.engine_service.db_service.upsert_trade_learning_record(
                    db,
                    trade,
                    horizon=horizon,
                    entry_reason=signal.reason,
                    entry_confidence=signal.confidence,
                    entry_change_pct=signal.change_pct,
                    open_positions_at_entry=open_positions_before_entry,
                )
            self._log_event(
                db,
                event_type="trade_opened",
                symbol=symbol,
                message="تم فتح صفقة جديدة بواسطة Angie.",
                details={
                    "entry_price": signal.price,
                    "quantity": order_response.filled_qty,
                    "atr_pct": signal.atr_pct,
                    "trailing_pct": trailing_pct,
                },
            )
            return signal.model_copy(update={"reason": "dip_buy_submitted"})

        if signal.action == "sell" and open_trade:
            closed_trade = self.engine_service.db_service.close_trade(db, open_trade, exit_price=signal.price)
            self._trailing_high_by_trade_id.pop(int(open_trade.id), None)
            self.engine_service.db_service.upsert_trade_learning_record(
                db,
                closed_trade,
                horizon=horizon,
                exit_reason=signal.reason,
                exit_confidence=signal.confidence,
                exit_change_pct=signal.change_pct,
                open_positions_at_exit=self.engine_service.db_service.count_open_positions(db),
            )
            self._log_event(
                db,
                event_type="trade_closed",
                symbol=symbol,
                message="تم إغلاق صفقة Angie.",
                details={"reason": signal.reason, "exit_price": signal.price, "quantity": open_trade.qty},
            )
            return signal.model_copy(update={"reason": "rebound_sell_submitted"})

        return signal

    def _build_reversion_signal(
        self,
        db,
        symbol: str,
        horizon: str,
        lookback_points: int,
        quote_context: dict | None = None,
    ) -> SignalResponse:
        lookback = max(lookback_points, _VOLATILITY_LOOKBACK_MIN)
        guard_cfg = self._get_guard_config(db)
        prices = self._get_latest_prices(db, symbol, lookback)
        if len(prices) < 3:
            return SignalResponse(
                symbol=symbol,
                action="hold",
                confidence=0.0,
                reason="insufficient_market_data",
            )

        latest = prices[0]
        previous = prices[1]
        if latest.price <= 0 or previous.price <= 0:
            return SignalResponse(
                symbol=symbol,
                action="hold",
                confidence=0.0,
                reason="invalid_price",
            )

        values = [point.price for point in prices if point.price and point.price > 0]
        volatility_pct = (max(values) - min(values)) / latest.price if values else 0.0
        closes_chronological = list(reversed(values))
        rsi = compute_rsi(closes_chronological) if closes_chronological else None
        atr_pct = (
            compute_atr_pct(closes_chronological, last_price=latest.price)
            if closes_chronological and latest.price and latest.price > 0
            else None
        )
        bb_middle = None
        bb_upper = None
        bb_lower = None
        if closes_chronological:
            bb = compute_bollinger_bands(closes_chronological)
            if bb is not None:
                bb_middle, bb_upper, bb_lower = bb
        minute_volume = None
        spread_pct = None
        vwap = None
        vwap_premium_pct = None
        if volatility_pct < _MIN_VOLATILITY_PCT:
            return SignalResponse(
                symbol=symbol,
                action="hold",
                confidence=0.0,
                price=latest.price,
                reason="low_volatility",
            )

        change_pct = (latest.price - previous.price) / previous.price
        dip_trigger = max(volatility_pct * _DIP_TRIGGER_RATIO, _MIN_VOLATILITY_PCT)
        rebound_trigger = max(volatility_pct * _REBOUND_TRIGGER_RATIO, _MIN_VOLATILITY_PCT)
        open_trade = self.engine_service.db_service.get_open_trade_by_symbol(db, symbol)

        if open_trade and self._holding_minutes(open_trade.created_at) >= guard_cfg["time_stop_minutes"]:
            # إذا كانت الصفقة ما زالت في ربح، اترك التريلينغ أو المنطق السعري يتصرف، ولا تغلقها فقط بسبب الوقت
            if open_trade.entry_price and latest.price > open_trade.entry_price:
                return SignalResponse(
                    symbol=symbol,
                    action="hold",
                    confidence=0.0,
                    price=latest.price,
                    change_pct=change_pct,
                    reason="time_stop_skipped_on_profit",
                    rsi=rsi,
                    atr_pct=atr_pct,
                    volatility_pct=volatility_pct,
                    minute_volume=minute_volume,
                )

            return SignalResponse(
                symbol=symbol,
                action="sell",
                confidence=1.0,
                price=latest.price,
                change_pct=change_pct,
                reason="time_stop_exit",
                rsi=rsi,
                atr_pct=atr_pct,
                volatility_pct=volatility_pct,
                minute_volume=minute_volume,
            )

        if open_trade:
            if change_pct >= rebound_trigger:
                confidence = min(change_pct / rebound_trigger, 1.0)
                return SignalResponse(
                    symbol=symbol,
                    action="sell",
                    confidence=confidence,
                    price=latest.price,
                    change_pct=change_pct,
                    reason="rebound_exit",
                    rsi=rsi,
                    atr_pct=atr_pct,
                    volatility_pct=volatility_pct,
                    minute_volume=minute_volume,
                )
            return SignalResponse(
                symbol=symbol,
                action="hold",
                confidence=min(abs(change_pct) / rebound_trigger, 1.0),
                price=latest.price,
                change_pct=change_pct,
                reason="waiting_rebound",
                rsi=rsi,
                atr_pct=atr_pct,
                volatility_pct=volatility_pct,
                minute_volume=minute_volume,
            )

        values_high = max(values) if values else latest.price
        values_low = min(values) if values else latest.price
        drop_from_recent_high = (latest.price - values_high) / values_high if values_high > 0 else 0.0
        sharp_drop_block_pct = guard_cfg["max_drop_pct"]

        # إذا كان السهم في ترند صاعد قوي (ارتداد كبير من القاع الأخير)، لا نطبق فلتر الهبوط الحاد
        strong_runup_from_low = 0.0
        if values_low > 0:
            strong_runup_from_low = (latest.price - values_low) / values_low

        if sharp_drop_block_pct > 0:
            if strong_runup_from_low < sharp_drop_block_pct and drop_from_recent_high <= -sharp_drop_block_pct:
                return SignalResponse(
                    symbol=symbol,
                    action="hold",
                    confidence=min(abs(drop_from_recent_high) / sharp_drop_block_pct, 1.0),
                    price=latest.price,
                    change_pct=change_pct,
                    reason="sharp_drop_block",
                    rsi=rsi,
                    atr_pct=atr_pct,
                    volatility_pct=volatility_pct,
                    minute_volume=minute_volume,
                )

        if quote_context:
            minute_volume = quote_context.get("minute_volume")
            spread_pct = quote_context.get("spread_pct")
            vwap = quote_context.get("vwap")

        min_minute_volume = guard_cfg["min_volume"]
        if minute_volume is not None and min_minute_volume > 0 and float(minute_volume) < min_minute_volume:
            return SignalResponse(
                symbol=symbol,
                action="hold",
                confidence=min((min_minute_volume - float(minute_volume)) / min_minute_volume, 1.0),
                price=latest.price,
                change_pct=change_pct,
                reason="low_volume",
                rsi=rsi,
                atr_pct=atr_pct,
                volatility_pct=volatility_pct,
                minute_volume=minute_volume,
            )

        max_spread_pct = guard_cfg["max_spread_pct"]
        if spread_pct is not None and max_spread_pct > 0 and float(spread_pct) > max_spread_pct:
            return SignalResponse(
                symbol=symbol,
                action="hold",
                confidence=min(float(spread_pct) / max_spread_pct, 1.0),
                price=latest.price,
                change_pct=change_pct,
                reason="wide_spread",
                rsi=rsi,
                atr_pct=atr_pct,
                volatility_pct=volatility_pct,
                minute_volume=minute_volume,
            )

        if guard_cfg["require_above_sma50"]:
            sma50 = self.market_data_service.get_daily_sma(symbol=symbol, days=_SMA_LOOKBACK_DAYS)
            if sma50 is not None and latest.price < sma50 and horizon != "scalp":
                return SignalResponse(
                    symbol=symbol,
                    action="hold",
                    confidence=min((sma50 - latest.price) / max(sma50, 0.01), 1.0),
                    price=latest.price,
                    change_pct=change_pct,
                    reason="below_sma50",
                    rsi=rsi,
                    atr_pct=atr_pct,
                    volatility_pct=volatility_pct,
                    minute_volume=minute_volume,
                )

        # فلاتر مخاطرة إضافية مبنية على RSI و ATR و Bollinger و VWAP قبل فتح مركز جديد
        if open_trade is None:
            # تخفيف محافظ في وضع التداول الورقي: السماح بمساحة أوسع قبل المنع
            rsi_overbought_level = 75.0
            atr_min_pct = 0.001  # 0.1%
            atr_max_pct = 0.12   # 12%
            vwap_premium_limit = 0.05  # 5% فوق VWAP
            if vwap is not None and vwap > 0:
                vwap_premium_pct = (latest.price - vwap) / vwap

            if rsi is not None and rsi > rsi_overbought_level:
                return SignalResponse(
                    symbol=symbol,
                    action="hold",
                    confidence=min(abs(change_pct) / max(dip_trigger, _MIN_VOLATILITY_PCT), 1.0),
                    price=latest.price,
                    change_pct=change_pct,
                    reason="rsi_overbought_block",
                    rsi=rsi,
                    atr_pct=atr_pct,
                    volatility_pct=volatility_pct,
                    minute_volume=minute_volume,
                )

            if atr_pct is not None:
                if atr_pct < atr_min_pct:
                    return SignalResponse(
                        symbol=symbol,
                        action="hold",
                        confidence=min(abs(change_pct) / max(dip_trigger, _MIN_VOLATILITY_PCT), 1.0),
                        price=latest.price,
                        change_pct=change_pct,
                        reason="atr_too_low",
                        rsi=rsi,
                        atr_pct=atr_pct,
                        volatility_pct=volatility_pct,
                        minute_volume=minute_volume,
                    )
                if atr_pct > atr_max_pct:
                    return SignalResponse(
                        symbol=symbol,
                        action="hold",
                        confidence=min(abs(change_pct) / max(dip_trigger, _MIN_VOLATILITY_PCT), 1.0),
                        price=latest.price,
                        change_pct=change_pct,
                        reason="atr_too_high",
                        rsi=rsi,
                        atr_pct=atr_pct,
                        volatility_pct=volatility_pct,
                        minute_volume=minute_volume,
                    )

        if change_pct <= -dip_trigger:
            # فلتر محافظ: تجنب الشراء إذا السعر أعلى من الحد العلوي لبولينجر أو بعيد جدًا عن VWAP
            if bb_upper is not None and latest.price > bb_upper:
                return SignalResponse(
                    symbol=symbol,
                    action="hold",
                    confidence=min(abs(change_pct) / max(dip_trigger, _MIN_VOLATILITY_PCT), 1.0),
                    price=latest.price,
                    change_pct=change_pct,
                    reason="bollinger_upper_block",
                    rsi=rsi,
                    atr_pct=atr_pct,
                    volatility_pct=volatility_pct,
                    minute_volume=minute_volume,
                )

            if vwap_premium_pct is not None and vwap_premium_pct > vwap_premium_limit:
                    return SignalResponse(
                        symbol=symbol,
                        action="hold",
                        confidence=min(abs(change_pct) / max(dip_trigger, _MIN_VOLATILITY_PCT), 1.0),
                        price=latest.price,
                        change_pct=change_pct,
                        reason="vwap_premium_block",
                        rsi=rsi,
                        atr_pct=atr_pct,
                        volatility_pct=volatility_pct,
                        minute_volume=minute_volume,
                        vwap_premium_pct=vwap_premium_pct,
                    )

            confidence = min(abs(change_pct) / dip_trigger, 1.0)
            return SignalResponse(
                symbol=symbol,
                action="buy",
                confidence=confidence,
                price=latest.price,
                change_pct=change_pct,
                reason="dip_entry",
                rsi=rsi,
                atr_pct=atr_pct,
                volatility_pct=volatility_pct,
                minute_volume=minute_volume,
                vwap_premium_pct=vwap_premium_pct,
            )

        return SignalResponse(
            symbol=symbol,
            action="hold",
            confidence=min(abs(change_pct) / dip_trigger, 1.0),
            price=latest.price,
            change_pct=change_pct,
            reason="waiting_dip",
            rsi=rsi,
            atr_pct=atr_pct,
            volatility_pct=volatility_pct,
            minute_volume=minute_volume,
            vwap_premium_pct=vwap_premium_pct,
        )

    def _get_latest_prices(self, db, symbol: str, lookback: int) -> list[MarketPrice]:
        statement = (
            select(MarketPrice)
            .where(MarketPrice.symbol == symbol)
            .order_by(MarketPrice.timestamp.desc(), MarketPrice.id.desc())
            .limit(lookback)
        )
        return list(db.scalars(statement))

    def _ensure_symbol_history(self, db, symbol: str, lookback_points: int) -> None:
        required_points = max(lookback_points, _VOLATILITY_LOOKBACK_MIN)
        existing = self._get_latest_prices(db, symbol, required_points)
        if len(existing) >= 3:
            return

        recent_bars = self.market_data_service.get_recent_minute_bars(symbol=symbol, limit=required_points)
        if not recent_bars:
            return

        known_timestamps = {point.timestamp for point in existing}
        for bar in recent_bars:
            timestamp = bar.get("timestamp")
            price = bar.get("price")
            if timestamp in known_timestamps:
                continue
            if price is None:
                continue
            self.market_data_service.create_snapshot(
                db,
                MarketSnapshotCreate(symbol=symbol, price=float(price), timestamp=timestamp),
            )
            known_timestamps.add(timestamp)

    def _resolve_symbols(self, symbols: list[str], symbol_source: str, monitoring_mode: str) -> list[str]:
        if symbol_source == "broker":
            broker_symbols = self._prioritize_symbols([], "broker", monitoring_mode)
            if broker_symbols:
                return broker_symbols

        cleaned = [str(symbol).strip().upper() for symbol in symbols if str(symbol).strip()]
        if cleaned:
            return self._prioritize_symbols(cleaned, "manual", monitoring_mode)

        try:
            broker_symbols = self._prioritize_symbols([], "broker", monitoring_mode)[:25]
            if broker_symbols:
                return broker_symbols
        except Exception:
            pass

        config = get_settings().market_data_symbols
        fallback = [symbol.strip().upper() for symbol in config.split(",") if symbol.strip()] or _DEFAULT_SYMBOLS
        return self._prioritize_symbols(fallback, "manual", monitoring_mode)

    def _prioritize_symbols(self, symbols: list[str], symbol_source: str, monitoring_mode: str) -> list[str]:
        if symbol_source == "broker":
            if monitoring_mode == "general":
                return self._build_general_universe(limit=50)

            try:
                activity = self.market_data_service.list_broker_activity(limit=50)
                prioritized = [
                    str(item.get("symbol", "")).strip().upper()
                    for item in activity
                    if str(item.get("symbol", "")).strip()
                ]
                if prioritized:
                    return prioritized
            except Exception:
                pass

            return self.market_data_service.list_broker_symbols(limit=50)

        cleaned = []
        seen = set()
        for symbol in symbols:
            normalized = str(symbol or "").strip().upper()
            if not normalized or normalized in seen:
                continue
            seen.add(normalized)
            cleaned.append(normalized)

        if not cleaned:
            return []

        if monitoring_mode == "general":
            return cleaned

        try:
            activity = self.market_data_service.list_broker_activity(limit=50)
            activity_rank = {
                str(item.get("symbol", "")).strip().upper(): index
                for index, item in enumerate(activity)
                if str(item.get("symbol", "")).strip()
            }
            original_order = {symbol: index for index, symbol in enumerate(cleaned)}
            cleaned.sort(key=lambda symbol: (activity_rank.get(symbol, 10_000), original_order[symbol]))
        except Exception:
            pass

        return cleaned

    def _build_general_universe(self, limit: int = 50) -> list[str]:
        ordered_symbols: list[str] = []
        seen: set[str] = set()

        def _add(symbol: str) -> None:
            normalized = str(symbol or "").strip().upper()
            if not normalized or normalized in seen:
                return
            seen.add(normalized)
            ordered_symbols.append(normalized)

        try:
            for symbol in self.market_data_service.list_broker_symbols(limit=limit):
                _add(symbol)
        except Exception:
            pass

        for symbol in get_settings().market_data_symbols.split(","):
            _add(symbol)

        db = SessionLocal()
        try:
            rows = db.execute(select(MarketPrice.symbol).distinct().limit(limit * 2)).all()
            for row in rows:
                _add(row[0])
        finally:
            db.close()

        for symbol in _DEFAULT_SYMBOLS:
            _add(symbol)

        return ordered_symbols[:limit]

    def _is_regular_market_open(self) -> bool:
        now_et = datetime.now(timezone.utc).astimezone(_US_EASTERN)
        if now_et.weekday() >= 5:
            return False
        return time(9, 30) <= now_et.time() <= time(16, 0)

    def _can_trade_now(self, symbol: str, side: str, guard_cfg: dict | None = None) -> bool:
        cfg = guard_cfg or self._get_guard_config(None)
        if self._is_regular_market_open():
            return True
        if (side or "").lower() == "sell":
            return True
        if cfg["allow_after_hours"]:
            return True
        allowlist = cfg["after_hours_allowlist"]
        return symbol.upper() in allowlist

    def _get_sharia_config(self, db) -> dict:
        enabled = True
        unknown_mode = _DEFAULT_SHARIA_UNKNOWN_MODE
        use_financial_screener = True
        debt_equity_max = 0.33
        interest_sales_max = 0.05
        receivables_market_cap_max = 0.33

        close_session = False
        session = db
        if session is None:
            session = SessionLocal()
            close_session = True

        try:
            row = self.engine_service.db_service.get_latest_settings(session)
            if row:
                if row.sharia_filter_enabled is not None:
                    enabled = bool(row.sharia_filter_enabled)
                mode_value = str(row.sharia_unknown_mode or "").strip().lower()
                if mode_value in {"warn", "strict"}:
                    unknown_mode = mode_value
                if row.sharia_use_financial_screener is not None:
                    use_financial_screener = bool(row.sharia_use_financial_screener)
                if row.sharia_debt_equity_max is not None:
                    debt_equity_max = max(float(row.sharia_debt_equity_max), 0.0)
                if row.sharia_interest_sales_max is not None:
                    interest_sales_max = max(float(row.sharia_interest_sales_max), 0.0)
                if row.sharia_receivables_market_cap_max is not None:
                    receivables_market_cap_max = max(float(row.sharia_receivables_market_cap_max), 0.0)
        finally:
            if close_session:
                session.close()

        return {
            "enabled": enabled,
            "unknown_mode": unknown_mode,
            "use_financial_screener": use_financial_screener,
            "debt_equity_max": debt_equity_max,
            "interest_sales_max": interest_sales_max,
            "receivables_market_cap_max": receivables_market_cap_max,
        }

    def _assess_sharia_status(self, symbol: str, sharia_cfg: dict | None = None, db=None) -> tuple[str, str | None]:
        cfg = sharia_cfg or self._get_sharia_config(None)
        if not cfg["enabled"]:
            return "allowed", None

        normalized_symbol = str(symbol or "").strip().upper()

        # Look up symbol in sharia_screening_profiles table
        profile = None
        if db is not None:
            profile = self.engine_service.db_service.get_sharia_profile_by_symbol(db, normalized_symbol)

        status = str(profile.compliance_status or "").strip().lower() if profile is not None else ""
        is_in_passlist = status == "compliant"

        # Explicitly non-compliant symbols are always blocked.
        if status == "non_compliant":
            return "blocked", "sharia_category_non_compliant"

        if not is_in_passlist:
            if cfg["unknown_mode"] == "strict":
                return "blocked", "sharia_reject_strict_mode"
            base_status, base_reason = "warn", "not_in_sharia_list"
        else:
            base_status, base_reason = "allowed", None

        # Optional financial screener check (applies whenever ratio data exists).
        if cfg.get("use_financial_screener") and profile is not None:
            debt_equity = float(profile.debt_equity) if profile.debt_equity is not None else None
            interest_sales = float(profile.interest_sales) if profile.interest_sales is not None else None
            receivables_market_cap = float(profile.receivables_market_cap) if profile.receivables_market_cap is not None else None

            if debt_equity is not None and debt_equity >= float(cfg["debt_equity_max"]):
                return "blocked", "sharia_screener_fail"
            if interest_sales is not None and interest_sales >= float(cfg["interest_sales_max"]):
                return "blocked", "sharia_screener_fail"
            if receivables_market_cap is not None and receivables_market_cap >= float(cfg["receivables_market_cap_max"]):
                return "blocked", "sharia_screener_fail"

        return base_status, base_reason

    @staticmethod
    def _parse_symbol_csv(value: str | None) -> set[str]:
        return {
            item.strip().upper()
            for item in str(value or "").split(",")
            if item.strip()
        }

    def _get_guard_config(self, db) -> dict:
        require_above_sma50 = True
        max_drop_pct = _DEFAULT_SHARP_DROP_BLOCK_PCT
        min_volume = _DEFAULT_MIN_MINUTE_VOLUME
        max_spread_pct = _DEFAULT_MAX_SPREAD_PCT
        time_stop_minutes = _DEFAULT_TIME_STOP_MINUTES
        trailing_pct = _DEFAULT_TRAILING_PCT
        allow_after_hours = False
        after_hours_allowlist = set(_AFTER_HOURS_BUY_ALLOWLIST)

        if db is None:
            return {
                "require_above_sma50": require_above_sma50,
                "max_drop_pct": max_drop_pct,
                "min_volume": min_volume,
                "max_spread_pct": max_spread_pct,
                "time_stop_minutes": time_stop_minutes,
                "trailing_pct": trailing_pct,
                "allow_after_hours": allow_after_hours,
                "after_hours_allowlist": after_hours_allowlist,
            }

        row = self.engine_service.db_service.get_latest_settings(db)
        if row:
            if row.filter_require_above_sma50 is not None:
                require_above_sma50 = bool(row.filter_require_above_sma50)
            if row.filter_max_drop_pct is not None:
                max_drop_pct = max(float(row.filter_max_drop_pct), 0.0)
            if row.filter_min_volume is not None:
                min_volume = max(float(row.filter_min_volume), 0.0)
            if row.filter_max_spread_pct is not None:
                max_spread_pct = max(float(row.filter_max_spread_pct), 0.0)
            if row.risk_time_stop_minutes is not None:
                time_stop_minutes = max(int(row.risk_time_stop_minutes), 0)
            if row.trailing_pct is not None:
                trailing_pct = max(float(row.trailing_pct), 0.0)
            if row.trading_allow_after_hours is not None:
                allow_after_hours = bool(row.trading_allow_after_hours)
            allowlist_text = str(row.trading_after_hours_allowlist or "").strip()
            if allowlist_text:
                after_hours_allowlist = {
                    item.strip().upper()
                    for item in allowlist_text.split(",")
                    if item.strip()
                }

        return {
            "require_above_sma50": require_above_sma50,
            "max_drop_pct": max_drop_pct,
            "min_volume": min_volume,
            "max_spread_pct": max_spread_pct,
            "time_stop_minutes": time_stop_minutes,
            "trailing_pct": trailing_pct,
            "allow_after_hours": allow_after_hours,
            "after_hours_allowlist": after_hours_allowlist,
        }

    def _log_event(
        self,
        db,
        event_type: str,
        message: str,
        symbol: str | None = None,
        details: dict | None = None,
        level: str = "info",
    ) -> None:
        if event_type == "trade_blocked":
            monitoring_service.increment("autopilot.trade_blocked_total")
        if level == "error":
            monitoring_service.increment("autopilot.event_error_total")
        try:
            self.engine_service.db_service.create_angie_log(
                db,
                AngieLogCreate(
                    level=level,
                    event_type=event_type,
                    symbol=symbol,
                    message=message,
                    details=json.dumps(details, ensure_ascii=True) if details else None,
                ),
            )
        except Exception as exc:
            db.rollback()
            print(f"[AngieLog ERROR] Failed to log event: {exc}")

    @staticmethod
    def _holding_minutes(created_at: datetime | None) -> float:
        if created_at is None:
            return 0.0
        now = datetime.utcnow()
        return max((now - created_at).total_seconds() / 60.0, 0.0)


autopilot_service = AngieAutopilotService()