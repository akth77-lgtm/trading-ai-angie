"""
IBKR connection management.

Architecture
------------
(_bg_loop / _bg_thread).  This is completely isolated from uvicorn's own
asyncio event loop so there are zero event-loop conflicts on Python 3.12+.

Callers on any thread (uvicorn worker threads, scripts, tests) use
``_bg_run(coroutine)`` which submits the coroutine to the background loop
and blocks until the result is ready.

Only **one** clientId stays registered in IBKR at all times.
"""

import asyncio
import logging
import random
import threading
from typing import Any

from app.core.config import get_settings
from app.modules.order_executor.schemas import (
    BrokerAccountSummaryResponse,
    CancelAllOrdersResponse,
    CancelOrderRequest,
    CancelOrderResponse,
    OrderRequest,
    OrderResponse,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Background event-loop thread
# ---------------------------------------------------------------------------
_bg_loop: asyncio.AbstractEventLoop | None = None
_bg_thread: threading.Thread | None = None
_loop_ready = threading.Event()
_start_lock = threading.Lock()


def _start_background_loop() -> asyncio.AbstractEventLoop:
    global _bg_loop, _bg_thread
    if _bg_thread is not None and _bg_thread.is_alive():
        return _bg_loop

    with _start_lock:
        if _bg_thread is not None and _bg_thread.is_alive():
            return _bg_loop

        def _run() -> None:
            global _bg_loop
            _bg_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(_bg_loop)
            _loop_ready.set()
            _bg_loop.run_forever()

        _loop_ready.clear()
        _bg_thread = threading.Thread(target=_run, daemon=True, name="ib-event-loop")
        _bg_thread.start()
        _loop_ready.wait(timeout=5)

    return _bg_loop


def _bg_run(coro: Any, timeout: float = 60) -> Any:
    loop = _start_background_loop()
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    return future.result(timeout=timeout)


# ---------------------------------------------------------------------------
# Singleton IB connection (lives in the background event loop)
# ---------------------------------------------------------------------------
_ib_instance = None
_ib_alock: asyncio.Lock | None = None


async def _get_alock() -> asyncio.Lock:
    global _ib_alock
    if _ib_alock is None:
        _ib_alock = asyncio.Lock()
    return _ib_alock


async def _connect_async():
    from ib_insync import IB

    settings = get_settings()
    base = settings.ib_client_id
    candidates = random.sample(range(1000, 9999), 15)
    if base not in candidates:
        candidates.insert(0, base)

    last_error = None
    for cid in candidates:
        ib = IB()
        try:
            await ib.connectAsync(
                settings.ib_host, settings.ib_port, clientId=cid, timeout=5
            )
            if ib.isConnected():
                logger.info("IBKR shared connection established (clientId=%s)", cid)
                return ib
        except Exception as exc:
            last_error = exc
            if ib.isConnected():
                ib.disconnect()

    msg = str(last_error).strip() if last_error else "unknown"
    raise ValueError(f"IB connection failed: {msg}")


async def _get_ib_async():
    global _ib_instance
    lock = await _get_alock()
    async with lock:
        if _ib_instance is None or not _ib_instance.isConnected():
            _ib_instance = await _connect_async()
        return _ib_instance


def check_ib_connection() -> bool:
    try:
        return _bg_run(_get_ib_async()) is not None
    except Exception:
        return False


# ---------------------------------------------------------------------------
# IBClient  (order execution)
# ---------------------------------------------------------------------------

class IBClient:
    @staticmethod
    def _resolve_target_account(ib, configured_account: str | None) -> str | None:
        configured = str(configured_account or "").strip()
        if configured:
            return configured

        try:
            managed = list(ib.managedAccounts() or [])
        except Exception:
            managed = []

        return str(managed[0]).strip() if managed else None

    def get_account_summary(self) -> BrokerAccountSummaryResponse:
        async def _do() -> BrokerAccountSummaryResponse:
            ib = await _get_ib_async()
            rows = await ib.accountSummaryAsync()
            if not rows:
                return BrokerAccountSummaryResponse(source="ibkr")

            by_tag: dict[str, object] = {}
            account_id = None
            currency = None
            for row in rows:
                tag = str(getattr(row, "tag", "") or "")
                value = getattr(row, "value", None)
                row_account = getattr(row, "account", None)
                row_currency = getattr(row, "currency", None)
                if row_account and not account_id:
                    account_id = str(row_account)
                if row_currency and not currency:
                    currency = str(row_currency)
                if tag and tag not in by_tag:
                    by_tag[tag] = value

            def _to_float(key: str) -> float | None:
                value = by_tag.get(key)
                if value is None:
                    return None
                try:
                    return float(value)
                except (TypeError, ValueError):
                    return None

            return BrokerAccountSummaryResponse(
                account_id=account_id,
                currency=currency,
                available_funds=_to_float("AvailableFunds"),
                buying_power=_to_float("BuyingPower"),
                net_liquidation=_to_float("NetLiquidation"),
                total_cash_value=_to_float("TotalCashValue"),
                unrealized_pnl=_to_float("UnrealizedPnL"),
                realized_pnl=_to_float("RealizedPnL"),
                maintenance_margin=_to_float("MaintMarginReq"),
                excess_liquidity=_to_float("ExcessLiquidity"),
                dividends=_to_float("Dividends"),
                source="ibkr",
            )

        return _bg_run(_do())

    def place_order(self, payload: OrderRequest) -> OrderResponse:
        async def _do() -> OrderResponse:
            from ib_insync import LimitOrder, MarketOrder, Order, Stock, StopOrder

            ib = await _get_ib_async()
            settings = get_settings()
            tif = self._map_time_in_force(payload.time_in_force)
            action = "BUY" if payload.side.lower() == "buy" else "SELL"
            order_type = str(payload.order_type or "market").strip().lower()
            limit_price = float(payload.limit_price or 0.0)
            order_qty = int(float(payload.quantity))
            if order_qty <= 0:
                raise ValueError("quantity must be at least 1")

            if order_type == "limit":
                if limit_price <= 0:
                    raise ValueError("limit_price must be greater than zero for limit orders")
                order = LimitOrder(action, order_qty, limit_price, tif=tif)
            else:
                order = MarketOrder(action, order_qty, tif=tif)

            target_account = self._resolve_target_account(ib, settings.ib_account)
            if target_account:
                order.account = target_account
            contract = Stock(payload.symbol, "SMART", "USD")

            async def _resolve_reference_price() -> float | None:
                if order_type == "limit" and limit_price > 0:
                    return limit_price

                try:
                    await ib.qualifyContractsAsync(contract)
                except Exception:
                    pass

                try:
                    tickers = await ib.reqTickersAsync(contract)
                except Exception:
                    return None

                if not tickers:
                    return None

                ticker = tickers[0]
                candidates = [
                    ticker.marketPrice() if hasattr(ticker, "marketPrice") else None,
                    getattr(ticker, "last", None),
                    getattr(ticker, "close", None),
                ]
                for candidate in candidates:
                    try:
                        numeric = float(candidate)
                    except (TypeError, ValueError):
                        continue
                    if numeric > 0:
                        return numeric

                return None

            trade = ib.placeOrder(contract, order)
            await asyncio.sleep(1)

            stop_price = payload.stop_loss
            if stop_price is None and payload.stop_loss_pct and payload.stop_loss_pct > 0:
                reference_price = await _resolve_reference_price()
                if reference_price and reference_price > 0:
                    factor = float(payload.stop_loss_pct) / 100.0
                    if action == "BUY":
                        stop_price = reference_price * (1.0 - factor)
                    else:
                        stop_price = reference_price * (1.0 + factor)

            if stop_price and stop_price > 0:
                stop_action = "SELL" if action == "BUY" else "BUY"
                stop_order = StopOrder(stop_action, order_qty, round(float(stop_price), 2), tif=tif)
                if target_account:
                    stop_order.account = target_account
                ib.placeOrder(contract, stop_order)

            if payload.trailing_stop and float(payload.trailing_stop) > 0:
                trail_action = "SELL" if action == "BUY" else "BUY"
                trailing_order = Order(
                    action=trail_action,
                    totalQuantity=order_qty,
                    orderType="TRAIL",
                    trailingPercent=float(payload.trailing_stop),
                    tif=tif,
                )
                if target_account:
                    trailing_order.account = target_account
                ib.placeOrder(contract, trailing_order)

            order_id = str(trade.order.orderId) if trade.order else ""
            broker_order_id = str(trade.order.permId) if trade.order else None
            status = trade.orderStatus.status if trade.orderStatus else "accepted"

            return OrderResponse(
                order_id=order_id or "ib",
                status=status,
                side=payload.side,
                symbol=payload.symbol,
                filled_qty=float(order_qty),
                broker_order_id=broker_order_id,
            )

        return _bg_run(_do())

    def list_open_orders(self) -> list[dict]:
        async def _do() -> list[dict]:
            ib = await _get_ib_async()
            await ib.reqAllOpenOrdersAsync()
            await asyncio.sleep(2)

            open_statuses = {"PreSubmitted", "Submitted", "PendingSubmit", "ApiPending"}
            tracked: list[tuple] = []
            contracts_for_quotes = []
            symbol_to_contract = {}

            for trade in ib.openTrades():
                if not trade.orderStatus or trade.orderStatus.status not in open_statuses:
                    continue
                contract = trade.contract
                order = trade.order
                tracked.append((trade, contract, order))
                symbol = str(getattr(contract, "symbol", "") or "").upper()
                if symbol and symbol not in symbol_to_contract:
                    symbol_to_contract[symbol] = contract
                    contracts_for_quotes.append(contract)

            quote_by_symbol: dict[str, float] = {}
            if contracts_for_quotes:
                try:
                    tickers = await ib.reqTickersAsync(*contracts_for_quotes)
                except Exception:
                    tickers = []

                for ticker in tickers or []:
                    contract = getattr(ticker, "contract", None)
                    symbol = str(getattr(contract, "symbol", "") or "").upper()
                    if not symbol:
                        continue

                    candidates = [
                        ticker.marketPrice() if hasattr(ticker, "marketPrice") else None,
                        getattr(ticker, "last", None),
                        getattr(ticker, "close", None),
                    ]
                    for candidate in candidates:
                        try:
                            numeric = float(candidate)
                        except (TypeError, ValueError):
                            continue
                        if numeric > 0:
                            quote_by_symbol[symbol] = numeric
                            break

            orders: list[dict] = []
            for trade, contract, order in tracked:
                symbol = str(getattr(contract, "symbol", "") or "").upper()
                order_type = str(getattr(order, "orderType", "") or "").upper()
                limit_price = getattr(order, "lmtPrice", None)
                aux_price = getattr(order, "auxPrice", None)

                order_price = None
                try:
                    if order_type == "LMT" and limit_price is not None and float(limit_price) > 0:
                        order_price = round(float(limit_price), 4)
                    elif aux_price is not None and float(aux_price) > 0:
                        order_price = round(float(aux_price), 4)
                except (TypeError, ValueError):
                    order_price = None

                current_price = quote_by_symbol.get(symbol)
                orders.append(
                    {
                        "order_id": str(order.orderId) if order else "",
                        "broker_order_id": str(order.permId) if order else None,
                        "symbol": symbol,
                        "action": getattr(order, "action", ""),
                        "quantity": int(float(getattr(order, "totalQuantity", 0.0)) or 0),
                        "status": trade.orderStatus.status,
                        "order_price": order_price,
                        "current_price": round(float(current_price), 4) if current_price is not None else None,
                    }
                )
            return orders

        return _bg_run(_do())

    def list_executions(self) -> list[dict]:
        async def _do() -> list[dict]:
            ib = await _get_ib_async()
            fills = await ib.reqExecutionsAsync()
            executions: list[dict] = []
            for fill in fills:
                contract = fill.contract
                execution = fill.execution
                executions.append({
                    "exec_id": getattr(execution, "execId", ""),
                    "order_id": str(getattr(execution, "orderId", "")),
                    "broker_order_id": str(getattr(execution, "permId", "") or "") or None,
                    "symbol": getattr(contract, "symbol", ""),
                    "side": getattr(execution, "side", ""),
                    "quantity": int(float(getattr(execution, "shares", 0.0)) or 0),
                    "price": float(getattr(execution, "price", 0.0)),
                    "time": getattr(execution, "time", ""),
                })
            return executions

        return _bg_run(_do())

    def cancel_order(self, payload: CancelOrderRequest) -> CancelOrderResponse:
        async def _do() -> CancelOrderResponse:
            ib = await _get_ib_async()
            await ib.reqAllOpenOrdersAsync()
            await asyncio.sleep(1)

            target_order_id = str(payload.order_id or "").strip()
            target_broker_order_id = str(payload.broker_order_id or "").strip()

            for trade in ib.openTrades():
                order = trade.order
                if order is None:
                    continue

                order_id = str(getattr(order, "orderId", "") or "")
                broker_order_id = str(getattr(order, "permId", "") or "")
                if target_order_id and order_id != target_order_id:
                    if not target_broker_order_id or broker_order_id != target_broker_order_id:
                        continue
                elif target_broker_order_id and broker_order_id != target_broker_order_id:
                    continue

                ib.cancelOrder(order)
                await asyncio.sleep(1)
                status = trade.orderStatus.status if trade.orderStatus else "PendingCancel"
                is_cancelled = status in {"Cancelled", "ApiCancelled"}
                message = None
                if status == "PendingCancel":
                    message = "Cancellation requested and awaiting broker confirmation."
                return CancelOrderResponse(
                    cancelled=is_cancelled,
                    status=status,
                    message=message,
                    order_id=order_id or None,
                    broker_order_id=broker_order_id or None,
                )

            return CancelOrderResponse(
                cancelled=False,
                status="not_found",
                message="Open order not found in IBKR.",
                order_id=target_order_id or None,
                broker_order_id=target_broker_order_id or None,
            )

        return _bg_run(_do())

    def cancel_all_orders(self) -> CancelAllOrdersResponse:
        async def _do() -> CancelAllOrdersResponse:
            ib = await _get_ib_async()
            await ib.reqAllOpenOrdersAsync()
            await asyncio.sleep(1)

            # Include PendingCancel so we can track orders still in broker cancellation flow.
            active_statuses = {"PreSubmitted", "Submitted", "PendingSubmit", "ApiPending", "PendingCancel"}
            cancelled_count = 0

            for trade in ib.openTrades():
                if not trade.orderStatus or trade.orderStatus.status not in active_statuses:
                    continue
                order = trade.order
                if order is None:
                    continue
                ib.cancelOrder(order)
                cancelled_count += 1

            # Ask IBKR to cancel any remaining orders globally (covers orders placed by other sessions).
            try:
                ib.reqGlobalCancel()
            except Exception:
                pass

            remaining_active = 0
            for _ in range(8):
                await asyncio.sleep(0.6)
                await ib.reqAllOpenOrdersAsync()
                remaining_active = sum(
                    1
                    for trade in ib.openTrades()
                    if trade.orderStatus
                    and trade.orderStatus.status in active_statuses
                    and trade.order is not None
                )
                if remaining_active == 0:
                    break

            if cancelled_count == 0 and remaining_active == 0:
                return CancelAllOrdersResponse(
                    cancelled_count=0,
                    status="no_open_orders",
                    message="No open orders found in IBKR.",
                )

            if remaining_active == 0:
                return CancelAllOrdersResponse(
                    cancelled_count=cancelled_count,
                    status="cancelled",
                    message=None,
                )

            return CancelAllOrdersResponse(
                cancelled_count=cancelled_count,
                status="partial",
                message=f"Cancellation requested, but {remaining_active} order(s) are still active in IBKR.",
            )

        return _bg_run(_do())

    def _map_time_in_force(self, tif: str) -> str:
        normalized = (tif or "day").lower()
        if normalized == "gtc":
            return "GTC"
        return "DAY"
