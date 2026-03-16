from __future__ import annotations

import os

import aiosqlite
import pytest_asyncio

os.environ["DB_PATH"] = ":memory:"

from app import database as db_mod  # noqa: E402
from app.database import _CREATE_TABLES  # noqa: E402


@pytest_asyncio.fixture
async def db():
    """Provide a fresh in-memory SQLite connection with schema applied."""
    conn = await aiosqlite.connect(":memory:")
    conn.row_factory = aiosqlite.Row
    await conn.executescript(_CREATE_TABLES)
    await conn.commit()
    yield conn
    await conn.close()
    # Reset shared connection state so other tests start clean
    db_mod._conn = None
