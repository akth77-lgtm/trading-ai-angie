from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.angie_engine.schemas import SignalRequest, SignalResponse
from app.modules.database.models import MarketPrice, Setting


class AngieEngineService:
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
