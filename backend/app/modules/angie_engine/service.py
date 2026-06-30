import concurrent.futures
import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.angie_engine.indicators import compute_atr_pct, compute_rsi
from app.modules.angie_engine.schemas import MarketScanResponse, MarketScanResult, SignalRequest, SignalResponse
from app.modules.database.models import MarketPrice, Setting

logger = logging.getLogger(__name__)

# ~80 liquid US equities used for market scanning
_SCAN_UNIVERSE = [
    "AAPL", "MSFT", "NVDA", "AMZN", "GOOG", "META", "TSLA", "BRK B", "UNH", "LLY",
    "JPM", "V", "XOM", "AVGO", "PG", "MA", "COST", "HD", "CVX", "MRK",
    "ABBV", "KO", "PEP", "ADBE", "WMT", "BAC", "CRM", "MCD", "ACN", "NKE",
    "TMO", "CSCO", "ABT", "ORCL", "DHR", "TXN", "LIN", "NEE", "PM", "QCOM",
    "AMGN", "UPS", "MS", "RTX", "HON", "SPGI", "INTU", "GS", "IBM", "CAT",
    "AMAT", "ISRG", "ELV", "MDT", "BKNG", "AXP", "SBUX", "GILD", "BMY", "CVS",
    "VRTX", "PLD", "ZTS", "REGN", "MMC", "CI", "NOW", "SYK", "MO", "SO",
    "AON", "DUK", "F", "GM", "UBER", "LYFT", "RIVN", "PLTR", "COIN", "SNOW",
]
from app.modules.database.schemas import SignalCreate, TradeCreate
from app.modules.database.service import DatabaseService
from app.modules.order_executor.schemas import OrderRequest
from app.modules.order_executor.service import OrderExecutorService
from app.modules.risk_manager.schemas import RiskCheckRequest
from app.modules.risk_manager.service import RiskManagerService


class AngieEngineService:
    def __init__(self) -> None:
        self.db_service = DatabaseService()
        self.order_service = OrderExecutorService()
        self.risk_service = RiskManagerService()

    def generate_signal(self, db: Session, payload: SignalRequest) -> SignalResponse:
        settings = self._get_latest_settings(db)
        if not settings:
            return SignalResponse(
                symbol=payload.symbol,
                action="hold",
                confidence=0.0,
                reason="settings_not_found",
            )

        if settings.jump_threshold <= 0:
            return SignalResponse(
                symbol=payload.symbol,
                action="hold",
                confidence=0.0,
                reason="invalid_jump_threshold",
            )

        lookback = max(payload.lookback_points, 2)
        prices = self._get_latest_prices(db, payload.symbol, lookback)
        if len(prices) < 2:
            return SignalResponse(
                symbol=payload.symbol,
                action="hold",
                confidence=0.0,
                reason="insufficient_market_data",
            )

        latest = prices[0]
        previous = prices[1]
        if previous.price == 0:
            return SignalResponse(
                symbol=payload.symbol,
                action="hold",
                confidence=0.0,
                price=latest.price,
                reason="invalid_previous_price",
            )

        change_pct = (latest.price - previous.price) / previous.price
        values = [point.price for point in prices if point.price and point.price > 0]
        volatility_pct = None
        if values and latest.price and latest.price > 0:
            volatility_pct = (max(values) - min(values)) / latest.price
        closes_chronological = list(reversed(values))
        rsi = compute_rsi(closes_chronological) if closes_chronological else None
        atr_pct = (
            compute_atr_pct(closes_chronological, last_price=latest.price)
            if closes_chronological and latest.price and latest.price > 0
            else None
        )
        threshold = settings.jump_threshold
        action = "hold"
        if change_pct >= threshold:
            action = "buy"
        elif change_pct <= -threshold:
            action = "sell"

        confidence = min(abs(change_pct) / threshold, 1.0) if threshold > 0 else 0.0

        return SignalResponse(
            symbol=payload.symbol,
            action=action,
            confidence=confidence,
            price=latest.price,
            change_pct=change_pct,
            reason="ok",
            rsi=rsi,
            atr_pct=atr_pct,
            volatility_pct=volatility_pct,
        )

    def process_signal(self, db: Session, payload: SignalRequest) -> SignalResponse:
        response = self.generate_signal(db, payload)
        self.db_service.create_signal(
            db,
            SignalCreate(
                symbol=response.symbol,
                horizon=payload.horizon,
                action=response.action,
                confidence=response.confidence,
                price=response.price,
                change_pct=response.change_pct,
                reason=response.reason,
            ),
        )

        if response.action not in {"buy", "sell"}:
            return response

        if response.action == "buy":
            learning_guard = self.db_service.get_trade_learning_guard(
                db,
                symbol=response.symbol,
                entry_reason=response.reason,
            )
            if learning_guard["blocked"]:
                return response.model_copy(update={"action": "hold", "reason": "learning_guard_blocked"})

        open_trade = None
        if response.action == "sell":
            open_trade = self.db_service.get_open_trade_by_symbol(db, response.symbol)
            if not open_trade:
                return response.model_copy(update={"action": "hold", "reason": "no_open_trade"})

        try:
            acct = self.order_service.get_account_summary()
            _available_funds = acct.available_funds
        except Exception:
            _available_funds = None
        risk_check = self.risk_service.evaluate(
            db,
            RiskCheckRequest(
                symbol=response.symbol,
                quantity=1.0,
                side=response.action,
                price=response.price,
                available_funds=_available_funds,
            ),
        )
        if not risk_check.allowed:
            return response.model_copy(update={"action": "hold", "reason": risk_check.reason})

        order_qty = risk_check.approved_quantity or 1.0
        settings = self.db_service.get_latest_settings(db)
        stop_loss = None
        trailing_stop = None
        if response.action == "buy" and settings and response.price is not None:
            if settings.stop_loss_pct > 0:
                stop_loss = response.price * (1 - (settings.stop_loss_pct / 100))
            if settings.trailing_pct > 0:
                trailing_stop = response.price * (settings.trailing_pct / 100)

        order_response = self.order_service.place_order(
            OrderRequest(
                symbol=response.symbol,
                side=response.action,
                quantity=order_qty,
                stop_loss=stop_loss,
                trailing_stop=trailing_stop,
            )
        )

        if response.action == "buy":
            open_positions_before_entry = self.db_service.count_open_positions(db)
            trade = self.db_service.create_trade(
                db,
                TradeCreate(
                    symbol=response.symbol,
                    side=response.action,
                    entry_price=response.price or 0.0,
                    qty=order_response.filled_qty,
                    stop_loss=stop_loss,
                    trailing_stop=trailing_stop,
                    status="open",
                ),
            )
            if not trade:
                raise ValueError("trade_not_saved")
            self.db_service.upsert_trade_learning_record(
                db,
                trade,
                horizon=payload.horizon,
                entry_reason=response.reason,
                entry_confidence=response.confidence,
                entry_change_pct=response.change_pct,
                open_positions_at_entry=open_positions_before_entry,
            )

        if response.action == "sell" and open_trade:
            closed_trade = self.db_service.close_trade(db, open_trade, exit_price=response.price)
            self.db_service.upsert_trade_learning_record(
                db,
                closed_trade,
                horizon=payload.horizon,
                exit_reason=response.reason,
                exit_confidence=response.confidence,
                exit_change_pct=response.change_pct,
                open_positions_at_exit=self.db_service.count_open_positions(db),
            )

        return response

    def market_scan(
        self,
        top_n: int = 10,
        horizon: str = "intraday",
        lookback_points: int = 2,
        only_actionable: bool = True,
        max_workers: int = 6,
    ) -> MarketScanResponse:
        """
        Scan _SCAN_UNIVERSE in parallel, fetch latest price via IBKR historical bars,
        save snapshots, generate signals and return top_n by confidence.
        """
        from app.modules.database.connection import SessionLocal
        from app.modules.market_data.schemas import MarketSnapshotCreate
        from app.modules.market_data.service import MarketDataService

        mds = MarketDataService()
        results: list[MarketScanResult] = []
        error_count = 0

        def _scan_one(symbol: str) -> MarketScanResult | None:
            db = SessionLocal()
            try:
                price, timestamp, _src = mds.get_live_snapshot(symbol)
                mds.create_snapshot(
                    db,
                    MarketSnapshotCreate(symbol=symbol, price=price, timestamp=timestamp),
                )
                sig = self.generate_signal(
                    db,
                    SignalRequest(symbol=symbol, horizon=horizon, lookback_points=lookback_points),
                )
                if only_actionable and sig.action not in {"buy", "sell"}:
                    return None
                return MarketScanResult(
                    symbol=symbol,
                    action=sig.action,
                    confidence=sig.confidence,
                    price=sig.price,
                    change_pct=sig.change_pct,
                    reason=sig.reason,
                    rsi=sig.rsi,
                    atr_pct=sig.atr_pct,
                    volatility_pct=sig.volatility_pct,
                )
            except Exception as exc:
                logger.debug("market_scan error for %s: %s", symbol, exc)
                return None
            finally:
                db.close()

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(_scan_one, sym): sym for sym in _SCAN_UNIVERSE}
            for future in concurrent.futures.as_completed(futures):
                result = future.result()
                if result is None:
                    error_count += 1
                else:
                    results.append(result)

        results.sort(key=lambda r: r.confidence, reverse=True)
        return MarketScanResponse(
            results=results[:top_n],
            scanned=len(_SCAN_UNIVERSE),
            top_n=top_n,
            errors=error_count,
        )

    def _get_latest_prices(self, db: Session, symbol: str, lookback: int) -> list[MarketPrice]:
        statement = (
            select(MarketPrice)
            .where(MarketPrice.symbol == symbol)
            .order_by(MarketPrice.timestamp.desc(), MarketPrice.id.desc())
            .limit(lookback)
        )
        return list(db.scalars(statement))

    def _get_latest_settings(self, db: Session) -> Setting | None:
        statement = select(Setting).order_by(Setting.updated_at.desc(), Setting.id.desc()).limit(1)
        return db.scalar(statement)
