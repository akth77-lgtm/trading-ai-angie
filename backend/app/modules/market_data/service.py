import asyncio
from datetime import datetime
import math
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modules.database.connection import initialize_database
from app.modules.database.models import MarketPrice
from app.modules.market_data.schemas import MarketSnapshotCreate
from app.modules.order_executor.ib_client import _bg_run, _get_ib_async


class MarketDataService:
    @staticmethod
    def _to_float(value: object) -> float | None:
        if value is None:
            return None
        try:
            if isinstance(value, str):
                normalized = value.replace(",", "").strip()
                if not normalized:
                    return None
                return float(normalized)
            return float(value)
        except (TypeError, ValueError):
            return None

    def list_broker_activity(self, limit: int = 50) -> list[dict]:
        async def _do() -> list[dict]:
            from ib_insync import ScannerSubscription

            ib = await _get_ib_async()
            normalized_limit = max(limit, 10)
            subscription = ScannerSubscription(
                instrument="STK",
                locationCode="STK.US.MAJOR",
                scanCode="MOST_ACTIVE",
                numberOfRows=normalized_limit,
            )

            rows = await ib.reqScannerDataAsync(subscription)
            activity_items: list[dict] = []
            for index, row in enumerate(rows or [], start=1):
                details = getattr(row, "contractDetails", None)
                contract = getattr(details, "contract", None)
                symbol = str(getattr(contract, "symbol", "") or "").strip().upper()
                if not symbol:
                    continue

                projection = self._to_float(getattr(row, "projection", None))
                distance = self._to_float(getattr(row, "distance", None))
                relative_volume = (
                    self._to_float(getattr(row, "relativeVolume", None))
                    or self._to_float(getattr(details, "relativeVolume", None))
                    or projection
                )
                volume = (
                    self._to_float(getattr(row, "volume", None))
                    or self._to_float(getattr(details, "volume", None))
                )

                if relative_volume is not None and relative_volume > 0:
                    activity_pct = min(max(relative_volume * 25.0, 1.0), 100.0)
                elif distance is not None and distance > 0:
                    activity_pct = min(max(distance * 25.0, 1.0), 100.0)
                else:
                    activity_pct = max(1.0, ((normalized_limit - index + 1) / normalized_limit) * 100.0)

                activity_items.append(
                    {
                        "symbol": symbol,
                        "rank": index,
                        "activity_pct": round(activity_pct, 2),
                        "volume": volume,
                        "relative_volume": relative_volume,
                        "source": "ibkr_scanner",
                    }
                )

            return activity_items[:limit]

        return _bg_run(_do())

    def list_broker_symbols(self, limit: int = 50) -> list[str]:
        try:
            activity = self.list_broker_activity(limit=limit)
            if activity:
                return [str(item.get("symbol", "")).upper() for item in activity if item.get("symbol")]
        except Exception:
            pass

        async def _do() -> list[str]:
            from ib_insync import ScannerSubscription

            ib = await _get_ib_async()
            symbols: list[str] = []

            def _add_symbol(value: object) -> None:
                symbol = str(value or "").strip().upper()
                if not symbol or symbol in symbols:
                    return
                symbols.append(symbol)

            try:
                subscription = ScannerSubscription(
                    instrument="STK",
                    locationCode="STK.US.MAJOR",
                    scanCode="MOST_ACTIVE",
                    numberOfRows=max(limit, 10),
                )
                rows = await ib.reqScannerDataAsync(subscription)
                for row in rows or []:
                    details = getattr(row, "contractDetails", None)
                    contract = getattr(details, "contract", None)
                    _add_symbol(getattr(contract, "symbol", None))
                    if len(symbols) >= limit:
                        return symbols[:limit]
            except Exception:
                pass

            try:
                await ib.reqAllOpenOrdersAsync()
                await asyncio.sleep(1)
                for trade in ib.trades():
                    contract = getattr(trade, "contract", None)
                    _add_symbol(getattr(contract, "symbol", None))
                    if len(symbols) >= limit:
                        return symbols[:limit]
            except Exception:
                pass

            try:
                fills = await ib.reqExecutionsAsync()
                for fill in fills or []:
                    contract = getattr(fill, "contract", None)
                    _add_symbol(getattr(contract, "symbol", None))
                    if len(symbols) >= limit:
                        return symbols[:limit]
            except Exception:
                pass

            return symbols[:limit]

        return _bg_run(_do())

    def _extract_price(self, ticker) -> float | None:
        candidates = [
            getattr(ticker, "last", None),
            ticker.marketPrice() if hasattr(ticker, "marketPrice") else None,
            getattr(ticker, "close", None),
            getattr(ticker, "bid", None),
            getattr(ticker, "ask", None),
        ]

        for value in candidates:
            if value is None:
                continue
            if isinstance(value, float) and math.isnan(value):
                continue
            if value <= 0:
                continue
            return float(value)
        return None

    def get_latest_snapshot(self, db: Session, symbol: str) -> MarketPrice | None:
        statement = (
            select(MarketPrice)
            .where(MarketPrice.symbol == symbol)
            .order_by(MarketPrice.timestamp.desc(), MarketPrice.id.desc())
            .limit(1)
        )
        return db.scalar(statement)

    def list_history(self, db: Session, symbol: str, limit: int, offset: int) -> list[MarketPrice]:
        statement = (
            select(MarketPrice)
            .where(MarketPrice.symbol == symbol)
            .order_by(MarketPrice.timestamp.desc(), MarketPrice.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(db.scalars(statement))

    def create_snapshot(self, db: Session, payload: MarketSnapshotCreate) -> MarketPrice:
        record = MarketPrice(**payload.model_dump())
        db.add(record)
        try:
            db.commit()
        except OperationalError as exc:
            db.rollback()
            message = str(exc).lower()
            if "no such table" not in message or "market_prices" not in message:
                raise
            initialize_database()
            db.add(record)
            db.commit()
        db.refresh(record)
        return record

    def get_daily_sma(self, symbol: str, days: int = 50) -> float | None:
        async def _do() -> float | None:
            from ib_insync import Stock

            ib = await _get_ib_async()
            contract = Stock(symbol.upper(), "SMART", "USD")
            bars = await ib.reqHistoricalDataAsync(
                contract,
                endDateTime="",
                durationStr=f"{max(days * 3, 90)} D",
                barSizeSetting="1 day",
                whatToShow="TRADES",
                useRTH=False,
                formatDate=1,
            )
            if not bars:
                return None

            closes = [float(bar.close) for bar in bars if getattr(bar, "close", 0) and float(bar.close) > 0]
            if len(closes) < days:
                return None
            window = closes[-days:]
            return sum(window) / len(window)

        try:
            return _bg_run(_do())
        except Exception:
            return None

    def get_live_quote_context(self, symbol: str) -> dict:
        extract = self._extract_price

        async def _do() -> dict:
            from ib_insync import Stock

            ib = await _get_ib_async()
            contract = Stock(symbol.upper(), "SMART", "USD")

            bars = await ib.reqHistoricalDataAsync(
                contract,
                endDateTime="",
                durationStr="2 D",
                barSizeSetting="1 min",
                whatToShow="TRADES",
                useRTH=False,
                formatDate=1,
            )

            price = None
            bar_time = datetime.utcnow()
            minute_volume = None
            vwap = None
            if bars:
                last_bar = bars[-1]
                price = float(last_bar.close)
                minute_volume = self._to_float(getattr(last_bar, "volume", None))
                bar_dt = last_bar.date
                bar_time = bar_dt if isinstance(bar_dt, datetime) else datetime.utcnow()

                # Conservative intraday VWAP over recent 1-min bars
                total_pv = 0.0
                total_vol = 0.0
                for bar in bars:
                    vol = self._to_float(getattr(bar, "volume", None)) or 0.0
                    if vol <= 0:
                        continue
                    typical_price = (float(bar.high) + float(bar.low) + float(bar.close)) / 3.0
                    total_pv += typical_price * vol
                    total_vol += vol
                if total_vol > 0:
                    vwap = total_pv / total_vol

            bid = None
            ask = None
            try:
                ib.reqMarketDataType(3)
                ticker = ib.reqMktData(contract, "", False, False)
                await asyncio.sleep(2)
                bid = self._to_float(getattr(ticker, "bid", None))
                ask = self._to_float(getattr(ticker, "ask", None))
                if price is None:
                    price = extract(ticker)
                ib.cancelMktData(contract)
            except Exception:
                pass

            if price is None or price <= 0:
                raise ValueError(f"No IBKR market price available for symbol '{symbol.upper()}'")

            spread_pct = None
            if bid is not None and ask is not None and bid > 0 and ask > 0 and ask >= bid:
                mid = (bid + ask) / 2
                if mid > 0:
                    spread_pct = (ask - bid) / mid

            return {
                "symbol": symbol.upper(),
                "price": float(price),
                "timestamp": bar_time,
                "source": "ibkr_historical" if bars else "ibkr_delayed",
                "bid": bid,
                "ask": ask,
                "spread_pct": spread_pct,
                "minute_volume": minute_volume,
                "vwap": vwap,
            }

        return _bg_run(_do())

    def get_recent_minute_bars(self, symbol: str, limit: int = 10) -> list[dict]:
        async def _do() -> list[dict]:
            from ib_insync import Stock

            ib = await _get_ib_async()
            contract = Stock(symbol.upper(), "SMART", "USD")
            normalized_limit = max(int(limit or 0), 3)
            bars = await ib.reqHistoricalDataAsync(
                contract,
                endDateTime="",
                durationStr="2 D",
                barSizeSetting="1 min",
                whatToShow="TRADES",
                useRTH=False,
                formatDate=1,
            )

            if not bars:
                return []

            items: list[dict] = []
            for bar in bars[-normalized_limit:]:
                close_price = self._to_float(getattr(bar, "close", None))
                if close_price is None or close_price <= 0:
                    continue

                bar_dt = getattr(bar, "date", None)
                timestamp = bar_dt if isinstance(bar_dt, datetime) else datetime.utcnow()
                items.append(
                    {
                        "symbol": symbol.upper(),
                        "price": float(close_price),
                        "timestamp": timestamp,
                        "volume": self._to_float(getattr(bar, "volume", None)),
                    }
                )

            return items

        try:
            return _bg_run(_do())
        except Exception:
            return []

    def get_live_snapshot(self, symbol: str) -> tuple[float, datetime, str]:
        quote = self.get_live_quote_context(symbol)
        return float(quote["price"]), quote["timestamp"], str(quote.get("source") or "ibkr")

    def get_company_profile(self, symbol: str) -> dict | None:
        async def _do() -> dict | None:
            from ib_insync import Stock

            ib = await _get_ib_async()
            contract = Stock(symbol.upper(), "SMART", "USD")
            details = await ib.reqContractDetailsAsync(contract)
            if not details:
                return None
            detail = details[0]
            return {
                "symbol": symbol.upper(),
                "name": detail.longName or symbol.upper(),
                "exchange": detail.contract.primaryExchange or detail.contract.exchange,
                "status": "active",
                "source": "ibkr",
            }

        try:
            return _bg_run(_do())
        except Exception:
            return None
