import uuid

from app.core.config import get_settings
from app.modules.order_executor.ib_client import IBClient

from app.modules.order_executor.schemas import (
    BrokerAccountSummaryResponse,
    CancelAllOrdersResponse,
    CancelOrderRequest,
    CancelOrderResponse,
    OrderRequest,
    OrderResponse,
    TradingMode,
)


_TRADING_MODE = "paper"  # "paper" or "live"


class OrderExecutorService:
    def place_order(self, payload: OrderRequest) -> OrderResponse:
        settings = get_settings()
        mode = _TRADING_MODE
        if settings.ib_enabled and mode == "live":
            return IBClient().place_order(payload)

        return OrderResponse(
            order_id=str(uuid.uuid4()),
            status="accepted",
            side=payload.side,
            symbol=payload.symbol,
            filled_qty=payload.quantity,
        )

    def list_open_orders(self) -> list[dict]:
        settings = get_settings()
        if settings.ib_enabled:
            return IBClient().list_open_orders()

        return []

    def list_executions(self) -> list[dict]:
        settings = get_settings()
        if settings.ib_enabled:
            return IBClient().list_executions()

        return []

    def cancel_order(self, payload: CancelOrderRequest) -> CancelOrderResponse:
        settings = get_settings()
        if settings.ib_enabled:
            return IBClient().cancel_order(payload)

        return CancelOrderResponse(
            cancelled=False,
            status="unsupported",
            message="Broker cancellation is unavailable while IBKR integration is disabled.",
            order_id=payload.order_id,
            broker_order_id=payload.broker_order_id,
        )

    def cancel_all_orders(self) -> CancelAllOrdersResponse:
        settings = get_settings()
        if settings.ib_enabled:
            return IBClient().cancel_all_orders()

        return CancelAllOrdersResponse(
            cancelled_count=0,
            status="unsupported",
            message="Broker cancellation is unavailable while IBKR integration is disabled.",
        )

    def get_account_summary(self) -> BrokerAccountSummaryResponse:
        settings = get_settings()
        if settings.ib_enabled:
            try:
                return IBClient().get_account_summary()
            except Exception:
                return BrokerAccountSummaryResponse(source="unavailable")

        return BrokerAccountSummaryResponse(source="unavailable")

    def get_trading_mode(self) -> TradingMode:
        return TradingMode(mode=_TRADING_MODE)

    def set_trading_mode(self, mode: str) -> TradingMode:
        global _TRADING_MODE
        normalized = (mode or "").strip().lower()
        if normalized not in {"paper", "live"}:
            normalized = "paper"
        _TRADING_MODE = normalized
        return TradingMode(mode=_TRADING_MODE)
