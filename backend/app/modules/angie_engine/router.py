from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.modules.angie_engine.schemas import SignalRequest, SignalResponse
from app.modules.angie_engine.service import AngieEngineService
from app.modules.database.connection import get_db
from app.modules.database.schemas import SignalCreate, TradeCreate
from app.modules.database.service import DatabaseService
from app.modules.order_executor.schemas import OrderRequest
from app.modules.order_executor.service import OrderExecutorService
from app.modules.risk_manager.schemas import RiskCheckRequest
from app.modules.risk_manager.service import RiskManagerService

router = APIRouter()
service = AngieEngineService()
order_service = OrderExecutorService()
risk_service = RiskManagerService()
db_service = DatabaseService()


@router.post("/signal", response_model=SignalResponse)
def create_signal(payload: SignalRequest, db: Session = Depends(get_db)) -> SignalResponse:
    response = service.generate_signal(db, payload)
    db_service.create_signal(
        db,
        SignalCreate(
            symbol=response.symbol,
            horizon=payload.horizon,
            action=response.action,
            confidence=response.confidence,
            price=response.price,
            change_pct=response.change_pct,
            reason=response.reason,
        ),
    )
    if response.action not in {"buy", "sell"}:
        return response

    open_trade = None
    if response.action == "sell":
        open_trade = db_service.get_open_trade_by_symbol(db, response.symbol)
        if not open_trade:
            return SignalResponse(
                **response.model_dump(),
                action="hold",
                reason="no_open_trade",
            )

    risk_check = risk_service.evaluate(
        db,
        RiskCheckRequest(
            symbol=response.symbol,
            quantity=1.0,
            side=response.action,
        ),
    )
    if not risk_check.allowed:
        return SignalResponse(
            **response.model_dump(),
            action="hold",
            reason=risk_check.reason,
        )

    order_qty = risk_check.approved_quantity or 1.0
    settings = db_service.get_latest_settings(db)
    stop_loss = None
    trailing_stop = None
    if response.action == "buy" and settings and response.price is not None:
        if settings.stop_loss_pct > 0:
            stop_loss = response.price * (1 - settings.stop_loss_pct)
        if settings.trailing_pct > 0:
            trailing_stop = response.price * settings.trailing_pct

    order_response = order_service.place_order(
        OrderRequest(
            symbol=response.symbol,
            side=response.action,
            quantity=order_qty,
            stop_loss=stop_loss,
            trailing_stop=trailing_stop,
        )
    )

    if response.action == "buy":
        trade = db_service.create_trade(
            db,
            TradeCreate(
                symbol=response.symbol,
                side=response.action,
                entry_price=response.price or 0.0,
                qty=order_response.filled_qty,
                stop_loss=stop_loss,
                trailing_stop=trailing_stop,
                status="open",
            ),
        )

        if not trade:
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Trade not saved")

    if response.action == "sell":
        if open_trade:
            db_service.close_trade(db, open_trade, exit_price=response.price)

    return response
