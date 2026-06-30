from pydantic import BaseModel


class OrderRequest(BaseModel):
    symbol: str
    side: str
    quantity: float
    order_type: str = "market"
    limit_price: float | None = None
    stop_loss: float | None = None
    stop_loss_pct: float | None = None
    trailing_stop: float | None = None
    time_in_force: str = "day"


class OrderResponse(BaseModel):
    order_id: str
    status: str
    side: str
    symbol: str
    filled_qty: float
    broker_order_id: str | None = None


class CancelOrderRequest(BaseModel):
    order_id: str | None = None
    broker_order_id: str | None = None


class CancelOrderResponse(BaseModel):
    cancelled: bool
    status: str
    message: str | None = None
    order_id: str | None = None
    broker_order_id: str | None = None


class CancelAllOrdersResponse(BaseModel):
    cancelled_count: int
    status: str
    message: str | None = None


class BrokerAccountSummaryResponse(BaseModel):
    account_id: str | None = None
    currency: str | None = None
    available_funds: float | None = None
    buying_power: float | None = None
    net_liquidation: float | None = None
    total_cash_value: float | None = None
    unrealized_pnl: float | None = None
    realized_pnl: float | None = None
    maintenance_margin: float | None = None
    excess_liquidity: float | None = None
    dividends: float | None = None
    source: str = "ibkr"


class TradingMode(BaseModel):
    mode: str
