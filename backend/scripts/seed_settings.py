#!/usr/bin/env python
import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__) + "/.."))

from app.core.config import get_settings
from app.modules.database.connection import SessionLocal
from app.modules.database.models import Base, Setting
from app.modules.database.schemas import SettingCreate
from app.modules.database.service import DatabaseService


async def seed_default_settings() -> None:
    """Seed default settings into the database if not already present."""
    db = SessionLocal()
    try:
        service = DatabaseService()
        existing = service.get_latest_settings(db)
        if existing:
            print(f"Settings already exist with id={existing.id}, skipping seed")
            return

        settings_payload = SettingCreate(
            jump_threshold=0.02,
            stop_loss_pct=0.05,
            trailing_pct=0.03,
            max_positions=5,
            base_order_qty=1.0,
            max_position_qty=10.0,
        )
        settings = service.create_settings(db, settings_payload)
        print(f"Seeded default settings: id={settings.id}")
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(seed_default_settings())
