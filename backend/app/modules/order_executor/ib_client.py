from app.core.config import get_settings
from app.modules.order_executor.schemas import OrderRequest, OrderResponse


class IBClient:
    def place_order(self, payload: OrderRequest) -> OrderResponse:
        self._ensure_event_loop()
        from ib_insync import MarketOrder, Stock

        ib = self._connect()

        try:
            tif = self._map_time_in_force(payload.time_in_force)
            action = "BUY" if payload.side.lower() == "buy" else "SELL"
            order = MarketOrder(action, payload.quantity, tif=tif)
            contract = Stock(payload.symbol, "SMART", "USD")
            trade = ib.placeOrder(contract, order)
            ib.sleep(1)

            order_id = str(trade.order.orderId) if trade.order else ""
            broker_order_id = str(trade.order.permId) if trade.order else None
            status = trade.orderStatus.status if trade.orderStatus else "accepted"

            return OrderResponse(
                order_id=order_id or "ib",
                status=status,
                side=payload.side,
                symbol=payload.symbol,
                filled_qty=payload.quantity,
                broker_order_id=broker_order_id,
            )
        finally:
            ib.disconnect()

    def list_open_orders(self) -> list[dict]:
        self._ensure_event_loop()
        ib = self._connect()
        try:
            ib.reqAllOpenOrders()
            ib.sleep(1)

            open_statuses = {"PreSubmitted", "Submitted", "PendingSubmit", "ApiPending"}
            orders: list[dict] = []
            for trade in ib.trades():
                if not trade.orderStatus or trade.orderStatus.status not in open_statuses:
                    continue

                contract = trade.contract
                order = trade.order
                orders.append(
                    {
                        "order_id": str(order.orderId) if order else "",
                        "broker_order_id": str(order.permId) if order else None,
                        "symbol": getattr(contract, "symbol", ""),
                        "action": getattr(order, "action", ""),
                        "quantity": float(getattr(order, "totalQuantity", 0.0)),
                        "status": trade.orderStatus.status,
                    }
                )

            return orders
        finally:
            ib.disconnect()

    def list_executions(self) -> list[dict]:
        self._ensure_event_loop()
        ib = self._connect()
        try:
            ib.reqExecutions()
            ib.sleep(1)

            executions: list[dict] = []
            for fill in ib.executions():
                contract = fill.contract
                execution = fill.execution
                executions.append(
                    {
                        "exec_id": getattr(execution, "execId", ""),
                        "order_id": str(getattr(execution, "orderId", "")),
                        "symbol": getattr(contract, "symbol", ""),
                        "side": getattr(execution, "side", ""),
                        "quantity": float(getattr(execution, "shares", 0.0)),
                        "price": float(getattr(execution, "price", 0.0)),
                        "time": getattr(execution, "time", ""),
                    }
                )

            return executions
        finally:
            ib.disconnect()

    def _map_time_in_force(self, tif: str) -> str:
        normalized = (tif or "day").lower()
        if normalized == "gtc":
            return "GTC"
        return "DAY"

    def _connect(self):
        from ib_insync import IB

        settings = get_settings()
        ib = IB()
        connected = ib.connect(settings.ib_host, settings.ib_port, clientId=settings.ib_client_id, timeout=5)
        if not connected:
            raise ValueError("IB connection failed")
        return ib

    def _ensure_event_loop(self) -> None:
        import asyncio

        try:
            asyncio.get_running_loop()
        except RuntimeError:
            asyncio.set_event_loop(asyncio.new_event_loop())
