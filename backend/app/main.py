import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

from app.core.config import get_settings
from app.modules.angie_engine.router import router as angie_engine_router
from app.modules.database.connection import SessionLocal, initialize_database
from app.modules.database.router import router as database_router
from app.modules.database.schemas import SettingCreate
from app.modules.database.service import DatabaseService
from app.modules.market_data.router import router as market_data_router
from app.modules.monitoring.router import router as monitoring_router
from app.modules.monitoring.service import monitoring_service
from app.modules.order_executor.ib_client import check_ib_connection
from app.modules.order_executor.router import router as order_executor_router
from app.modules.risk_manager.router import router as risk_manager_router

settings = get_settings()
app = FastAPI(title=settings.app_name, version=settings.app_version)


def _ensure_default_runtime_settings() -> None:
    # Keep test fixtures deterministic; runtime auto-bootstrap is only for real runs.
    if settings.environment.lower() == "test":
        return

    db = SessionLocal()
    try:
        service = DatabaseService()
        existing = service.get_latest_settings(db)
        if existing is not None:
            return

        service.create_settings(
            db,
            SettingCreate(
                jump_threshold=0.05,
                stop_loss_pct=0.7,
                trailing_pct=0.5,
                max_positions=5,
                base_order_qty=1.0,
                max_position_qty=10.0,
                autopilot_interval_seconds=5,
                autopilot_horizon="intraday",
                autopilot_lookback_points=2,
            ),
        )
    except Exception:
        # Readiness endpoint will report blockers if bootstrap fails.
        pass
    finally:
        db.close()

# Allow local frontend dev servers to call backend APIs from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def capture_request_metrics(request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    try:
        monitoring_service.observe_request(
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            latency_ms=elapsed_ms,
        )
    except Exception:
        pass
    return response


@app.on_event("startup")
def startup_initialize_database() -> None:
    initialize_database()
    _ensure_default_runtime_settings()


@app.get("/ib-connection-test")
def ib_connection_test() -> dict:
    try:
        connected = check_ib_connection()
        if connected:
            return {"status": "connected"}
        return {"status": "failed", "error": "not connected"}
    except Exception as exc:
        error = str(exc).strip() or repr(exc)
        return {"status": "failed", "error": error}


@app.get("/", response_class=HTMLResponse)
def root() -> str:
    return """
    <html>
        <head><title>KramCo AI Backend</title></head>
        <body>
            <h1>مرحبا بك في KramCo AI Backend</h1>
            <p>الخادم يعمل بنجاح!<br>
            <a href='/docs'>واجهة التوثيق (Swagger UI)</a></p>
        </body>
    </html>
    """


app.include_router(market_data_router, prefix="/market-data", tags=["market_data"])
app.include_router(angie_engine_router, prefix="/angie-engine", tags=["angie_engine"])
app.include_router(order_executor_router, prefix="/order-executor", tags=["order_executor"])
app.include_router(risk_manager_router, prefix="/risk_manager", tags=["risk_manager"])
app.include_router(database_router, prefix="/database", tags=["database"])
app.include_router(monitoring_router, prefix="/monitoring", tags=["monitoring"])


@app.get("/health")
def health_check() -> dict:
    return {"status": "ok", "app": settings.app_name}
