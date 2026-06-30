from app.modules.order_executor.schemas import (
    CancelAllOrdersResponse,
    CancelOrderResponse,
    OrderResponse,
)


def test_order_pending_cancel_then_disappears(client, monkeypatch) -> None:
    from app.modules.order_executor import router as order_router

    state = {
        "orders": [],
        "next_order_id": 1001,
        "pending_stage": 0,
    }

    def _place_order(payload):
        order_id = str(state["next_order_id"])
        state["next_order_id"] += 1
        broker_order_id = f"BRK-{order_id}"
        state["orders"] = [
            {
                "order_id": order_id,
                "broker_order_id": broker_order_id,
                "symbol": str(payload.symbol).upper(),
                "action": "BUY" if str(payload.side).lower() == "buy" else "SELL",
                "quantity": float(payload.quantity),
                "status": "Submitted",
            }
        ]
        return OrderResponse(
            order_id=order_id,
            status="Submitted",
            side=str(payload.side),
            symbol=str(payload.symbol).upper(),
            filled_qty=float(payload.quantity),
            broker_order_id=broker_order_id,
        )

    def _list_open_orders():
        if state["pending_stage"] == 2 and state["orders"]:
            state["orders"] = []
            state["pending_stage"] = 0
            return []
        if state["pending_stage"] == 1:
            state["pending_stage"] = 2
        return list(state["orders"])

    def _cancel_order(payload):
        if not state["orders"]:
            return CancelOrderResponse(cancelled=False, status="not_found", message="Open order not found")

        target_order_id = str(payload.order_id or "")
        target_broker_order_id = str(payload.broker_order_id or "")
        current = state["orders"][0]
        if target_order_id and target_order_id != current["order_id"] and target_broker_order_id != current["broker_order_id"]:
            return CancelOrderResponse(cancelled=False, status="not_found", message="Open order not found")
        if target_broker_order_id and target_broker_order_id != current["broker_order_id"]:
            return CancelOrderResponse(cancelled=False, status="not_found", message="Open order not found")

        current["status"] = "PendingCancel"
        state["pending_stage"] = 1
        return CancelOrderResponse(
            cancelled=False,
            status="PendingCancel",
            message="Cancellation requested and awaiting broker confirmation.",
            order_id=current["order_id"],
            broker_order_id=current["broker_order_id"],
        )

    monkeypatch.setattr(order_router.service, "place_order", _place_order)
    monkeypatch.setattr(order_router.service, "list_open_orders", _list_open_orders)
    monkeypatch.setattr(order_router.service, "cancel_order", _cancel_order)

    place_response = client.post(
        "/order-executor/order",
        json={
            "symbol": "aapl",
            "side": "buy",
            "quantity": 1,
            "order_type": "market",
            "time_in_force": "day",
        },
    )
    assert place_response.status_code == 200

    open_response = client.get("/order-executor/orders")
    assert open_response.status_code == 200
    open_orders = open_response.json()
    assert len(open_orders) == 1
    assert open_orders[0]["status"] == "Submitted"

    cancel_response = client.post(
        "/order-executor/orders/cancel",
        json={
            "order_id": open_orders[0]["order_id"],
            "broker_order_id": open_orders[0]["broker_order_id"],
        },
    )
    assert cancel_response.status_code == 200
    cancel_payload = cancel_response.json()
    assert cancel_payload["cancelled"] is False
    assert cancel_payload["status"] == "PendingCancel"

    pending_view = client.get("/order-executor/orders")
    assert pending_view.status_code == 200
    assert len(pending_view.json()) == 1
    assert pending_view.json()[0]["status"] == "PendingCancel"

    final_view = client.get("/order-executor/orders")
    assert final_view.status_code == 200
    assert final_view.json() == []


def test_cancel_all_orders_clears_open_list(client, monkeypatch) -> None:
    from app.modules.order_executor import router as order_router

    state = {
        "orders": [
            {
                "order_id": "2001",
                "broker_order_id": "BRK-2001",
                "symbol": "AAPL",
                "action": "BUY",
                "quantity": 1.0,
                "status": "Submitted",
            },
            {
                "order_id": "2002",
                "broker_order_id": "BRK-2002",
                "symbol": "MSFT",
                "action": "SELL",
                "quantity": 2.0,
                "status": "PreSubmitted",
            },
        ]
    }

    def _list_open_orders():
        return list(state["orders"])

    def _cancel_all_orders():
        cancelled_count = len(state["orders"])
        state["orders"] = []
        return CancelAllOrdersResponse(cancelled_count=cancelled_count, status="cancelled", message=None)

    monkeypatch.setattr(order_router.service, "list_open_orders", _list_open_orders)
    monkeypatch.setattr(order_router.service, "cancel_all_orders", _cancel_all_orders)

    before = client.get("/order-executor/orders")
    assert before.status_code == 200
    assert len(before.json()) == 2

    cancel_all = client.post("/order-executor/orders/cancel-all")
    assert cancel_all.status_code == 200
    payload = cancel_all.json()
    assert payload["status"] == "cancelled"
    assert payload["cancelled_count"] == 2

    after = client.get("/order-executor/orders")
    assert after.status_code == 200
    assert after.json() == []
