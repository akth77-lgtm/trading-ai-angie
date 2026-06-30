from pydantic import BaseModel


class RiskCheckRequest(BaseModel):
    symbol: str
    quantity: float
    side: str
    price: float | None = None
    available_funds: float | None = None


class RiskCheckResponse(BaseModel):
    allowed: bool
    reason: str | None = None
    approved_quantity: float | None = None
    funds_used: float | None = None
