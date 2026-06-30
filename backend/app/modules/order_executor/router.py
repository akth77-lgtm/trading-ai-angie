from fastapi import APIRouter

from app.modules.order_executor.schemas import (
    BrokerAccountSummaryResponse,
    CancelAllOrdersResponse,
    CancelOrderRequest,
    CancelOrderResponse,
    OrderRequest,
    TradingMode,
)
from app.modules.order_executor.service import OrderExecutorService

router = APIRouter()
service = OrderExecutorService()


@router.post("/order")
def submit_order(payload: OrderRequest) -> dict:
    response = service.place_order(payload)
    return response.model_dump()


@router.get("/orders")
def list_open_orders() -> list[dict]:
    return service.list_open_orders()


@router.get("/executions")
def list_executions() -> list[dict]:
    return service.list_executions()


@router.post("/orders/cancel", response_model=CancelOrderResponse)
def cancel_order(payload: CancelOrderRequest) -> CancelOrderResponse:
    return service.cancel_order(payload)


@router.post("/orders/cancel-all", response_model=CancelAllOrdersResponse)
def cancel_all_orders() -> CancelAllOrdersResponse:
    return service.cancel_all_orders()


@router.get("/account-summary", response_model=BrokerAccountSummaryResponse)
def get_account_summary() -> BrokerAccountSummaryResponse:
    return service.get_account_summary()


@router.get("/mode", response_model=TradingMode)
def get_trading_mode() -> TradingMode:
    return service.get_trading_mode()


@router.post("/mode", response_model=TradingMode)
def set_trading_mode(payload: TradingMode) -> TradingMode:
    return service.set_trading_mode(payload.mode)
