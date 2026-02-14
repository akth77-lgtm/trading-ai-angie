from fastapi import APIRouter

from app.modules.order_executor.schemas import OrderRequest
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
