import threading
import time

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.database.connection import get_db
from app.modules.database.models import MarketPrice, ShariaScreeningProfile
from app.modules.market_data.service import MarketDataService
from app.modules.market_data.schemas import (
    BrokerActivityRead,
    CompanyProfileRead,
    DashboardQuoteRead,
    LiveMarketSnapshotRead,
    MarketSnapshotCreate,
    MarketSnapshotRead,
)

router = APIRouter()
service = MarketDataService()
DEFAULT_DASHBOARD_WATCHLIST = ["AAPL", "TSLA", "MSFT", "NVDA", "AMZN", "META", "GOOGL"]
_DASHBOARD_CACHE_TTL_SECONDS = 10.0
_dashboard_cache_lock = threading.Lock()
_dashboard_cache: dict[tuple[int, bool], tuple[float, list[DashboardQuoteRead]]] = {}


@router.get("/symbols", response_model=list[str])
def list_symbols(db: Session = Depends(get_db)) -> list[str]:
    symbols = db.query(MarketPrice.symbol).distinct().all()
    return [s[0] for s in symbols]


@router.get("/broker-symbols", response_model=list[str])
def list_broker_symbols(limit: int = 50) -> list[str]:
    return service.list_broker_symbols(limit=limit)


@router.get("/broker-activity", response_model=list[BrokerActivityRead])
def list_broker_activity(limit: int = 50) -> list[BrokerActivityRead]:
    return service.list_broker_activity(limit=limit)


@router.get("/snapshot/{symbol}", response_model=MarketSnapshotRead)
def get_snapshot(symbol: str, db: Session = Depends(get_db)) -> MarketSnapshotRead:
    snapshot = service.get_latest_snapshot(db, symbol)
    if not snapshot:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Snapshot not found")
    return snapshot


@router.get("/history/{symbol}", response_model=list[MarketSnapshotRead])
def get_history(
    symbol: str,
    limit: int = 200,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[MarketSnapshotRead]:
    return service.list_history(db, symbol, limit=limit, offset=offset)


@router.post("/snapshot", response_model=MarketSnapshotRead, status_code=status.HTTP_201_CREATED)
def create_snapshot(
    payload: MarketSnapshotCreate,
    db: Session = Depends(get_db),
) -> MarketSnapshotRead:
    return service.create_snapshot(db, payload)


@router.get("/live/{symbol}", response_model=LiveMarketSnapshotRead)
def get_live_snapshot(
    symbol: str,
    save: bool = True,
    db: Session = Depends(get_db),
) -> LiveMarketSnapshotRead:
    try:
        price, timestamp, source = service.get_live_snapshot(symbol)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    saved_id = None
    if save:
        saved = service.create_snapshot(
            db,
            MarketSnapshotCreate(symbol=symbol.upper(), price=price, timestamp=timestamp),
        )
        saved_id = saved.id

    return LiveMarketSnapshotRead(
        symbol=symbol.upper(),
        price=price,
        timestamp=timestamp,
        source=source,
        saved=save,
        saved_id=saved_id,
    )


@router.get("/company/{symbol}", response_model=CompanyProfileRead)
def get_company_profile(symbol: str) -> CompanyProfileRead:
    profile = service.get_company_profile(symbol)
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Company profile not found")
    return CompanyProfileRead(**profile)


@router.get("/dashboard", response_model=list[DashboardQuoteRead])
def get_market_dashboard(
    limit: int = 12,
    save: bool = False,
    response: Response = None,
    db: Session = Depends(get_db),
) -> list[DashboardQuoteRead]:
    normalized_limit = min(max(limit, 1), 30)
    cache_key = (normalized_limit, bool(save))
    if response is not None:
        response.headers["X-Cache"] = "BYPASS" if save else "MISS"

    if not save:
        now = time.monotonic()
        with _dashboard_cache_lock:
            cached = _dashboard_cache.get(cache_key)
            if cached is not None:
                cached_at, cached_rows = cached
                if (now - cached_at) < _DASHBOARD_CACHE_TTL_SECONDS:
                    if response is not None:
                        response.headers["X-Cache"] = "HIT"
                    return [row.model_copy() for row in cached_rows]

    most_active_symbols: list[str] = []
    activity_by_symbol: dict[str, float] = {}
    try:
        active_rows = service.list_broker_activity(limit=max(normalized_limit, 10))
        for row in active_rows:
            symbol = str(row.get("symbol") or "").strip().upper()
            if not symbol:
                continue
            if symbol not in most_active_symbols:
                most_active_symbols.append(symbol)
            activity_by_symbol[symbol] = float(row.get("activity_pct") or 0.0)
    except Exception:
        most_active_symbols = []
        activity_by_symbol = {}

    seen: set[str] = set()
    symbols: list[str] = []

    def _add_symbol(value: str | None) -> None:
        symbol = str(value or "").strip().upper()
        if not symbol or symbol in seen:
            return
        seen.add(symbol)
        symbols.append(symbol)

    for symbol in most_active_symbols:
        _add_symbol(symbol)

    db_symbols = db.query(MarketPrice.symbol).distinct().limit(normalized_limit * 3).all()
    for row in db_symbols:
        _add_symbol(row[0])

    for symbol in DEFAULT_DASHBOARD_WATCHLIST:
        _add_symbol(symbol)

    symbols = symbols[:normalized_limit]
    if not symbols:
        return []

    sharia_rows = list(
        db.scalars(
            select(ShariaScreeningProfile).where(ShariaScreeningProfile.symbol.in_(symbols))
        )
    )
    sharia_map = {str(row.symbol).upper(): row for row in sharia_rows}

    output: list[DashboardQuoteRead] = []
    for symbol in symbols:
        price = None
        timestamp = None
        source = "snapshot"

        try:
            price, timestamp, source = service.get_live_snapshot(symbol)
            if save:
                service.create_snapshot(
                    db,
                    MarketSnapshotCreate(symbol=symbol, price=float(price), timestamp=timestamp),
                )
        except Exception:
            snapshot = service.get_latest_snapshot(db, symbol)
            if snapshot:
                price = float(snapshot.price)
                timestamp = snapshot.timestamp
                source = "snapshot"

        if price is None or timestamp is None:
            continue

        sharia_profile = sharia_map.get(symbol)
        is_sharia = False
        if sharia_profile is not None:
            sharia_status = str(sharia_profile.compliance_status or "").strip().lower()
            is_sharia = sharia_status == "compliant"

        output.append(
            DashboardQuoteRead(
                symbol=symbol,
                company_name=str(getattr(sharia_profile, "company_name", None) or symbol),
                current_price=float(price),
                source=str(source or "ibkr"),
                timestamp=timestamp,
                activity_pct=float(activity_by_symbol.get(symbol, 0.0)),
                is_most_active=symbol in most_active_symbols,
                is_sharia=is_sharia,
            )
        )

    if not save:
        with _dashboard_cache_lock:
            _dashboard_cache[cache_key] = (time.monotonic(), [row.model_copy() for row in output])
        if response is not None:
            response.headers["X-Cache"] = "MISS"

    return output
