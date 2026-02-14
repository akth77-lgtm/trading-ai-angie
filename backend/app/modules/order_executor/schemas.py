from pydantic import BaseModel


class OrderRequest(BaseModel):
    symbol: str
    side: str
    quantity: float
    order_type: str = "market"
    stop_loss: float | None = None
    trailing_stop: float | None = None
    time_in_force: str = "day"


class OrderResponse(BaseModel):
    order_id: str
    status: str
    side: str
    symbol: str
    filled_qty: float
    broker_order_id: str | None = None
