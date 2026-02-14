from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.modules.risk_manager.schemas import RiskCheckRequest
from app.modules.risk_manager.service import RiskManagerService
from app.modules.database.connection import get_db

router = APIRouter()
service = RiskManagerService()


@router.post("/check")
def run_check(payload: RiskCheckRequest, db: Session = Depends(get_db)) -> dict:
    response = service.evaluate(db, payload)
    return response.model_dump()
