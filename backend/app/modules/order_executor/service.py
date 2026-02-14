import uuid

from app.core.config import get_settings
from app.modules.order_executor.ib_client import IBClient

from app.modules.order_executor.schemas import OrderRequest, OrderResponse


class OrderExecutorService:
    def place_order(self, payload: OrderRequest) -> OrderResponse:
        settings = get_settings()
        if settings.ib_enabled:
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
