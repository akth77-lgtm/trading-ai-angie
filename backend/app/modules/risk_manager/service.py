from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.database.models import Setting, Trade
from app.modules.risk_manager.schemas import RiskCheckRequest, RiskCheckResponse


class RiskManagerService:
    def evaluate(self, db: Session, payload: RiskCheckRequest) -> RiskCheckResponse:
        settings = self._get_latest_settings(db)
        if not settings:
            return RiskCheckResponse(allowed=False, reason="settings_not_found")

        open_positions = self._count_open_positions(db)
        if open_positions >= settings.max_positions:
            return RiskCheckResponse(allowed=False, reason="max_positions_reached")

        if payload.quantity <= 0:
            return RiskCheckResponse(allowed=False, reason="invalid_quantity")

        approved_qty = self._calculate_position_size(settings, open_positions)
        if approved_qty <= 0:
            return RiskCheckResponse(allowed=False, reason="position_size_zero")

        return RiskCheckResponse(allowed=True, approved_quantity=approved_qty)

    def _get_latest_settings(self, db: Session) -> Setting | None:
        statement = select(Setting).order_by(Setting.updated_at.desc(), Setting.id.desc()).limit(1)
        return db.scalar(statement)

    def _count_open_positions(self, db: Session) -> int:
        statement = select(Trade).where(Trade.status == "open")
        return len(list(db.scalars(statement)))

    def _calculate_position_size(self, settings: Setting, open_positions: int) -> float:
        base_qty = settings.base_order_qty
        if settings.max_position_qty <= 0:
            return max(base_qty, 0.0)

        divisor = max(open_positions + 1, 1)
        scaled_qty = settings.max_position_qty / divisor
        return max(min(base_qty, scaled_qty), 0.0)
