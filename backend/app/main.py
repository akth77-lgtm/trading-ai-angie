from fastapi import FastAPI

from app.core.config import get_settings
from app.modules.angie_engine.router import router as angie_engine_router
from app.modules.database.router import router as database_router
from app.modules.market_data.router import router as market_data_router
from app.modules.order_executor.router import router as order_executor_router
from app.modules.risk_manager.router import router as risk_manager_router

settings = get_settings()

app = FastAPI(title=settings.app_name, version=settings.app_version)

app.include_router(market_data_router, prefix="/market-data", tags=["market_data"])
app.include_router(angie_engine_router, prefix="/angie-engine", tags=["angie_engine"])
app.include_router(order_executor_router, prefix="/order-executor", tags=["order_executor"])
app.include_router(risk_manager_router, prefix="/risk-manager", tags=["risk_manager"])
app.include_router(database_router, prefix="/database", tags=["database"])


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok", "app": settings.app_name}
