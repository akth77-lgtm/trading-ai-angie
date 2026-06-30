from datetime import datetime
import html
import re
import time
from urllib.request import Request, urlopen

from sqlalchemy import or_, select, text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.modules.database.connection import engine, initialize_database
from app.modules.database.models import AngieLog, Setting, ShariaScreeningProfile, Signal, Trade, TradeLearningRecord
from app.modules.database.schemas import (
    AngieLogCreate,
    ConnectionStatus,
    SettingCreate,
    SettingUpdate,
    ShariaScreeningProfileUpsert,
    SignalCreate,
    TradeCreate,
    TradeUpdate,
)


class DatabaseService:
    HALALSIGNALZ_DEFAULT_URL = "https://www.halalsignalz.com/stock-passlist"
    LEARNING_MIN_SYMBOL_SAMPLES = 3
    LEARNING_MIN_REASON_SAMPLES = 5
    LEARNING_MIN_WIN_RATE = 40.0

    @staticmethod
    def _commit_with_retry(db: Session, retries: int = 3, base_delay_seconds: float = 0.15) -> None:
        for attempt in range(retries):
            try:
                db.commit()
                return
            except OperationalError as exc:
                db.rollback()
                if "database is locked" not in str(exc).lower() or attempt >= retries - 1:
                    raise
                time.sleep(base_delay_seconds * (attempt + 1))
            except SQLAlchemyError:
                db.rollback()
                raise

    @staticmethod
    def _retry_read_on_missing_table(db: Session, operation, *, table_names: list[str]):
        try:
            return operation()
        except OperationalError as exc:
            message = str(exc).lower()
            expected_markers = [f"no such table: {table_name}".lower() for table_name in table_names]
            if "no such table" not in message or not any(marker in message for marker in expected_markers):
                raise
            db.rollback()
            initialize_database()
            return operation()

    def health(self) -> ConnectionStatus:
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return ConnectionStatus(status="connected")
        except SQLAlchemyError:
            return ConnectionStatus(status="disconnected")

    def list_trades(self, db: Session, limit: int, offset: int) -> list[Trade]:
        statement = select(Trade).order_by(Trade.created_at.desc()).limit(limit).offset(offset)
        return self._retry_read_on_missing_table(db, lambda: list(db.scalars(statement)), table_names=["trades"])

    def get_trade(self, db: Session, trade_id: int) -> Trade | None:
        return self._retry_read_on_missing_table(db, lambda: db.get(Trade, trade_id), table_names=["trades"])

    def get_trade_by_execution_id(self, db: Session, execution_id: str) -> Trade | None:
        if not execution_id:
            return None
        statement = select(Trade).where(
            or_(Trade.entry_execution_id == execution_id, Trade.exit_execution_id == execution_id)
        )
        return self._retry_read_on_missing_table(db, lambda: db.scalar(statement), table_names=["trades"])

    def get_trade_summary(self, db: Session) -> dict:
        trades = self._retry_read_on_missing_table(db, lambda: list(db.scalars(select(Trade))), table_names=["trades"])

        closed_trades = [
            trade
            for trade in trades
            if trade.status == "closed" and trade.closed_at is not None and trade.exit_price is not None
        ]
        winning_trades = [
            trade
            for trade in closed_trades
            if ((trade.exit_price or 0.0) - (trade.entry_price or 0.0)) * (trade.qty or 0.0) > 0
        ]
        profit_loss = sum(
            ((trade.exit_price or 0.0) - (trade.entry_price or 0.0)) * (trade.qty or 0.0)
            for trade in closed_trades
        )
        active_positions = sum(1 for trade in trades if trade.status == "open")

        return {
            "total_trades": len(trades),
            "closed_trades": len(closed_trades),
            "win_rate": (len(winning_trades) / len(closed_trades) * 100) if closed_trades else 0.0,
            "profit_loss": profit_loss,
            "active_positions": active_positions,
        }

    def get_trade_learning_summary(self, db: Session) -> dict:
        records = list(db.scalars(select(TradeLearningRecord).order_by(TradeLearningRecord.created_at.desc())))
        closed_records = [record for record in records if record.pnl is not None]
        profitable_records = [record for record in closed_records if (record.pnl or 0.0) > 0]
        losing_records = [record for record in closed_records if (record.pnl or 0.0) < 0]

        grouped: dict[str, list[TradeLearningRecord]] = {}
        grouped_by_symbol: dict[str, list[TradeLearningRecord]] = {}
        for record in closed_records:
            reason = str(record.entry_reason or "unknown").strip() or "unknown"
            grouped.setdefault(reason, []).append(record)
            symbol = str(record.symbol or "").strip().upper() or "UNKNOWN"
            grouped_by_symbol.setdefault(symbol, []).append(record)

        by_entry_reason = []
        for reason, items in sorted(grouped.items(), key=lambda item: item[0]):
            wins = sum(1 for item in items if (item.pnl or 0.0) > 0)
            avg_pnl = sum(float(item.pnl or 0.0) for item in items) / len(items)
            by_entry_reason.append(
                {
                    "reason": reason,
                    "trades": len(items),
                    "win_rate": (wins / len(items) * 100.0) if items else 0.0,
                    "avg_pnl": avg_pnl,
                }
            )

        by_symbol = []
        for symbol, items in sorted(grouped_by_symbol.items(), key=lambda item: item[0]):
            wins = sum(1 for item in items if (item.pnl or 0.0) > 0)
            avg_pnl = sum(float(item.pnl or 0.0) for item in items) / len(items)
            avg_pnl_pct = sum(float(item.pnl_pct or 0.0) for item in items) / len(items)
            by_symbol.append(
                {
                    "symbol": symbol,
                    "trades": len(items),
                    "win_rate": (wins / len(items) * 100.0) if items else 0.0,
                    "avg_pnl": avg_pnl,
                    "avg_pnl_pct": avg_pnl_pct,
                }
            )
        by_symbol.sort(key=lambda item: (item["avg_pnl"], item["win_rate"]), reverse=True)

        best_entry_reason = max(by_entry_reason, key=lambda item: item["avg_pnl"])["reason"] if by_entry_reason else None
        worst_entry_reason = min(by_entry_reason, key=lambda item: item["avg_pnl"])["reason"] if by_entry_reason else None
        avg_pnl = sum(float(record.pnl or 0.0) for record in closed_records) / len(closed_records) if closed_records else 0.0
        avg_pnl_pct = sum(float(record.pnl_pct or 0.0) for record in closed_records) / len(closed_records) if closed_records else 0.0

        return {
            "total_records": len(records),
            "closed_records": len(closed_records),
            "profitable_records": len(profitable_records),
            "losing_records": len(losing_records),
            "avg_pnl": avg_pnl,
            "avg_pnl_pct": avg_pnl_pct,
            "best_entry_reason": best_entry_reason,
            "worst_entry_reason": worst_entry_reason,
            "by_entry_reason": by_entry_reason,
            "by_symbol": by_symbol,
        }

    def get_trade_learning_guard(self, db: Session, *, symbol: str, entry_reason: str | None) -> dict:
        normalized_symbol = str(symbol or "").strip().upper()
        normalized_reason = str(entry_reason or "unknown").strip() or "unknown"
        records = list(
            db.scalars(
                select(TradeLearningRecord).where(
                    TradeLearningRecord.entry_reason == normalized_reason,
                    TradeLearningRecord.pnl.is_not(None),
                )
            )
        )
        if not records:
            return {"blocked": False, "scope": None, "reason": None, "trades": 0, "win_rate": 0.0, "avg_pnl": 0.0}

        symbol_records = [record for record in records if record.symbol == normalized_symbol]
        scope = None
        candidate_records: list[TradeLearningRecord] = []

        if len(symbol_records) >= self.LEARNING_MIN_SYMBOL_SAMPLES:
            scope = "symbol_reason"
            candidate_records = symbol_records
        elif len(records) >= self.LEARNING_MIN_REASON_SAMPLES:
            scope = "reason"
            candidate_records = records
        else:
            return {"blocked": False, "scope": None, "reason": None, "trades": len(symbol_records), "win_rate": 0.0, "avg_pnl": 0.0}

        wins = sum(1 for record in candidate_records if (record.pnl or 0.0) > 0)
        total = len(candidate_records)
        win_rate = (wins / total * 100.0) if total else 0.0
        avg_pnl = sum(float(record.pnl or 0.0) for record in candidate_records) / total if total else 0.0
        blocked = avg_pnl < 0 and win_rate < self.LEARNING_MIN_WIN_RATE

        return {
            "blocked": blocked,
            "scope": scope,
            "reason": normalized_reason,
            "trades": total,
            "win_rate": win_rate,
            "avg_pnl": avg_pnl,
        }

    def get_open_trade_by_symbol(self, db: Session, symbol: str) -> Trade | None:
        statement = (
            select(Trade)
            .where(Trade.symbol == symbol, Trade.status == "open")
            .order_by(Trade.created_at.desc(), Trade.id.desc())
            .limit(1)
        )
        return self._retry_read_on_missing_table(db, lambda: db.scalar(statement), table_names=["trades"])

    def list_open_trades(self, db: Session) -> list[Trade]:
        statement = select(Trade).where(Trade.status == "open")
        return self._retry_read_on_missing_table(db, lambda: list(db.scalars(statement)), table_names=["trades"])

    def count_open_positions(self, db: Session) -> int:
        return len(self.list_open_trades(db))

    def get_trade_learning_record(self, db: Session, trade_id: int) -> TradeLearningRecord | None:
        statement = select(TradeLearningRecord).where(TradeLearningRecord.trade_id == trade_id).limit(1)
        return db.scalar(statement)

    def upsert_trade_learning_record(
        self,
        db: Session,
        trade: Trade,
        *,
        horizon: str | None = None,
        entry_reason: str | None = None,
        exit_reason: str | None = None,
        entry_confidence: float | None = None,
        exit_confidence: float | None = None,
        entry_change_pct: float | None = None,
        exit_change_pct: float | None = None,
        open_positions_at_entry: int | None = None,
        open_positions_at_exit: int | None = None,
    ) -> TradeLearningRecord:
        record = self.get_trade_learning_record(db, trade.id)
        if record is None:
            record = TradeLearningRecord(
                trade_id=trade.id,
                symbol=trade.symbol,
                source=trade.source or "system",
            )
            db.add(record)

        record.symbol = trade.symbol
        record.source = trade.source or record.source or "system"
        record.horizon = horizon or record.horizon
        record.entry_reason = entry_reason or record.entry_reason
        record.exit_reason = exit_reason or record.exit_reason
        record.entry_confidence = entry_confidence if entry_confidence is not None else record.entry_confidence
        record.exit_confidence = exit_confidence if exit_confidence is not None else record.exit_confidence
        record.entry_change_pct = entry_change_pct if entry_change_pct is not None else record.entry_change_pct
        record.exit_change_pct = exit_change_pct if exit_change_pct is not None else record.exit_change_pct
        record.entry_price = trade.entry_price if trade.entry_price is not None else record.entry_price
        record.exit_price = trade.exit_price if trade.exit_price is not None else record.exit_price
        record.qty = trade.qty if trade.qty is not None else record.qty
        record.open_positions_at_entry = open_positions_at_entry if open_positions_at_entry is not None else record.open_positions_at_entry
        record.open_positions_at_exit = open_positions_at_exit if open_positions_at_exit is not None else record.open_positions_at_exit

        if trade.created_at and trade.closed_at:
            record.hold_minutes = max((trade.closed_at - trade.created_at).total_seconds() / 60.0, 0.0)

        if trade.entry_price is not None and trade.exit_price is not None and trade.qty is not None:
            record.pnl = (trade.exit_price - trade.entry_price) * trade.qty
            if trade.entry_price > 0:
                record.pnl_pct = ((trade.exit_price - trade.entry_price) / trade.entry_price) * 100.0

        record.updated_at = datetime.utcnow()
        self._commit_with_retry(db)
        db.refresh(record)
        return record

    def create_trade(self, db: Session, payload: TradeCreate) -> Trade:
        trade = Trade(**payload.model_dump())
        db.add(trade)
        self._commit_with_retry(db)
        db.refresh(trade)
        return trade

    def update_trade(self, db: Session, trade: Trade, payload: TradeUpdate) -> Trade:
        updates = payload.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(trade, key, value)
        self._commit_with_retry(db)
        db.refresh(trade)
        return trade

    def close_trade(self, db: Session, trade: Trade, exit_price: float | None) -> Trade:
        trade.status = "closed"
        trade.exit_price = exit_price
        trade.closed_at = trade.closed_at or datetime.utcnow()
        self._commit_with_retry(db)
        db.refresh(trade)
        return trade

    def sync_broker_executions(self, db: Session, executions: list[dict]) -> int:
        synced_count = 0

        for execution in sorted(executions, key=self._execution_sort_key):
            execution_id = str(execution.get("exec_id") or "").strip()
            if not execution_id or self.get_trade_by_execution_id(db, execution_id):
                continue

            symbol = str(execution.get("symbol") or "").strip()
            side = str(execution.get("side") or "").upper()
            quantity = float(execution.get("quantity") or 0.0)
            quantity = float(int(quantity)) if quantity > 0 else 0.0
            price = float(execution.get("price") or 0.0)
            broker_order_id = self._normalize_optional_str(execution.get("broker_order_id"))
            executed_at = self._coerce_datetime(execution.get("time")) or datetime.utcnow()

            if not symbol or quantity <= 0:
                continue

            if side == "BUY":
                trade = Trade(
                    symbol=symbol,
                    side="buy",
                    entry_price=price,
                    qty=quantity,
                    status="open",
                    broker_order_id=broker_order_id,
                    entry_execution_id=execution_id,
                    source="ibkr",
                    created_at=executed_at,
                )
                db.add(trade)
                self._commit_with_retry(db)
                synced_count += 1
                continue

            if side == "SELL":
                open_trade = self.get_open_trade_by_symbol(db, symbol)
                if open_trade:
                    open_trade.exit_price = price
                    open_trade.closed_at = executed_at
                    open_trade.status = "closed"
                    open_trade.exit_execution_id = execution_id
                    open_trade.broker_order_id = broker_order_id or open_trade.broker_order_id
                    open_trade.source = open_trade.source or "ibkr"
                    self._commit_with_retry(db)
                    synced_count += 1
                    continue

                trade = Trade(
                    symbol=symbol,
                    side="sell",
                    entry_price=price,
                    exit_price=price,
                    qty=quantity,
                    status="closed",
                    broker_order_id=broker_order_id,
                    entry_execution_id=execution_id,
                    exit_execution_id=execution_id,
                    source="ibkr",
                    created_at=executed_at,
                    closed_at=executed_at,
                )
                db.add(trade)
                self._commit_with_retry(db)
                synced_count += 1

        return synced_count

    @staticmethod
    def _normalize_optional_str(value: object) -> str | None:
        text_value = str(value or "").strip()
        return text_value or None

    @staticmethod
    def _coerce_datetime(value: object) -> datetime | None:
        if isinstance(value, datetime):
            return value
        if isinstance(value, str) and value:
            normalized = value.replace("Z", "+00:00")
            try:
                return datetime.fromisoformat(normalized)
            except ValueError:
                return None
        return None

    @staticmethod
    def _execution_sort_key(execution: dict) -> str:
        return str(execution.get("time") or execution.get("exec_id") or "")

    def get_latest_settings(self, db: Session) -> Setting | None:
        statement = select(Setting).order_by(Setting.updated_at.desc(), Setting.id.desc()).limit(1)
        return self._retry_read_on_missing_table(db, lambda: db.scalar(statement), table_names=["settings"])

    def create_settings(self, db: Session, payload: SettingCreate) -> Setting:
        settings = Setting(**payload.model_dump())
        db.add(settings)
        self._commit_with_retry(db)
        db.refresh(settings)
        return settings

    def update_settings(self, db: Session, settings: Setting, payload: SettingUpdate) -> Setting:
        updates = payload.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(settings, key, value)
        self._commit_with_retry(db)
        db.refresh(settings)
        return settings

    def list_signals(self, db: Session, limit: int, offset: int) -> list[Signal]:
        statement = select(Signal).order_by(Signal.created_at.desc(), Signal.id.desc()).limit(limit).offset(offset)
        return list(db.scalars(statement))

    def create_signal(self, db: Session, payload: SignalCreate) -> Signal:
        signal = Signal(**payload.model_dump())
        db.add(signal)
        self._commit_with_retry(db)
        db.refresh(signal)
        return signal

    def list_angie_logs(self, db: Session, limit: int, offset: int) -> list[AngieLog]:
        statement = select(AngieLog).order_by(AngieLog.created_at.desc(), AngieLog.id.desc()).limit(limit).offset(offset)
        return list(db.scalars(statement))

    def create_angie_log(self, db: Session, payload: AngieLogCreate) -> AngieLog:
        record = AngieLog(**payload.model_dump())
        db.add(record)
        self._commit_with_retry(db)
        db.refresh(record)
        return record

    def delete_sharia_profile(self, db: Session, symbol: str) -> bool:
        statement = select(ShariaScreeningProfile).where(ShariaScreeningProfile.symbol == str(symbol or "").strip().upper()).limit(1)
        record = db.scalar(statement)
        if record is None:
            return False
        db.delete(record)
        self._commit_with_retry(db)
        return True

    def get_sharia_profile_by_symbol(self, db: Session, symbol: str) -> ShariaScreeningProfile | None:
        statement = (
            select(ShariaScreeningProfile)
            .where(ShariaScreeningProfile.symbol == str(symbol or "").strip().upper())
            .limit(1)
        )
        return db.scalar(statement)

    def list_sharia_profiles(self, db: Session, limit: int, offset: int) -> list[ShariaScreeningProfile]:
        statement = (
            select(ShariaScreeningProfile)
            .order_by(ShariaScreeningProfile.symbol.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(db.scalars(statement))

    def upsert_sharia_profile(self, db: Session, payload: ShariaScreeningProfileUpsert) -> ShariaScreeningProfile:
        symbol = str(payload.symbol or "").strip().upper()
        statement = select(ShariaScreeningProfile).where(ShariaScreeningProfile.symbol == symbol).limit(1)
        record = db.scalar(statement)

        if record is None:
            record = ShariaScreeningProfile(symbol=symbol)
            db.add(record)

        updates = payload.model_dump(exclude_unset=True)
        updates["symbol"] = symbol
        updates["updated_at"] = datetime.utcnow()
        for key, value in updates.items():
            setattr(record, key, value)

        self._commit_with_retry(db)
        db.refresh(record)
        return record

    def sync_sharia_profiles_from_halalsignalz(self, db: Session, source_url: str | None = None) -> dict:
        url = str(source_url or self.HALALSIGNALZ_DEFAULT_URL).strip() or self.HALALSIGNALZ_DEFAULT_URL
        html_text = self._fetch_html(url)
        parsed_items = self._parse_halalsignalz_stock_list(html_text)

        synced_symbols: list[str] = []
        now = datetime.utcnow()
        for item in parsed_items:
            payload = ShariaScreeningProfileUpsert(
                symbol=item["symbol"],
                company_name=item.get("company_name"),
                sector=item.get("sector"),
                compliance_status="compliant",
                source_url=url,
                last_synced_at=now,
                source="halalsignalz",
                notes="synced_from_halalsignalz",
            )
            self.upsert_sharia_profile(db, payload)
            synced_symbols.append(item["symbol"])

        return {
            "source_url": url,
            "synced": len(synced_symbols),
            "symbols": synced_symbols,
        }

    @staticmethod
    def _fetch_html(url: str) -> str:
        request = Request(
            url,
            headers={
                "User-Agent": "AngieBot/1.0 (+https://localhost)",
                "Accept": "text/html,application/xhtml+xml",
            },
        )
        with urlopen(request, timeout=20) as response:
            return response.read().decode("utf-8", errors="ignore")

    @classmethod
    def _parse_halalsignalz_stock_list(cls, html_text: str) -> list[dict]:
        # Strip scripts/styles and convert basic block tags to new lines for easier text parsing.
        cleaned = re.sub(r"<script[\\s\\S]*?</script>", " ", html_text, flags=re.IGNORECASE)
        cleaned = re.sub(r"<style[\\s\\S]*?</style>", " ", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"</?(p|li|div|h1|h2|h3|h4|br|section|article|ul|ol)[^>]*>", "\n", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"<[^>]+>", " ", cleaned)
        cleaned = html.unescape(cleaned)
        cleaned = re.sub(r"\r", "\n", cleaned)
        cleaned = re.sub(r"\n+", "\n", cleaned)

        sector_pattern = re.compile(r"([A-Za-z][A-Za-z&/ \-]{2,})\s*\((\d{1,3})\)")
        stock_pattern = re.compile(
            r"^[•\-*]?\s*([A-Za-z0-9 .,'&/\-]+?)\s*\(([A-Z][A-Z0-9.\-]{0,9})\)\s*[–-]\s*\(([^)]*)\)",
            re.IGNORECASE,
        )

        current_sector = None
        by_symbol: dict[str, dict] = {}

        for raw_line in cleaned.split("\n"):
            line = re.sub(r"\s+", " ", raw_line).strip()
            if not line:
                continue

            # Sector headers often look like "Technology & Software (17)".
            if "(" in line and ")" in line and " - " not in line and "–" not in line:
                sectors = sector_pattern.findall(line)
                if sectors:
                    current_sector = sectors[0][0].strip()

            stock_match = stock_pattern.match(line)
            if not stock_match:
                continue

            company_name = stock_match.group(1).strip()
            symbol = stock_match.group(2).strip().upper()
            if not symbol:
                continue

            by_symbol[symbol] = {
                "symbol": symbol,
                "company_name": company_name,
                "sector": current_sector,
            }

        return list(by_symbol.values())
