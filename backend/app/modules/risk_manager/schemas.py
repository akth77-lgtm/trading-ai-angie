from pydantic import BaseModel


class RiskCheckRequest(BaseModel):
    symbol: str
    quantity: float
    side: str


class RiskCheckResponse(BaseModel):
    allowed: bool
    reason: str | None = None
    approved_quantity: float | None = None
