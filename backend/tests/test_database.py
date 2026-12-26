import time
from types import SimpleNamespace

from sqlalchemy import text
from sqlalchemy.pool import base as pool_base

from app.database import engine


async def test_the_first_query_after_the_database_slept_works(monkeypatch, db_session):
    """O Neon gratuito dorme com 5 minutos sem uso e fecha as conexões do lado dele."""
    async with engine.connect() as conn:
        pid = await conn.scalar(text("SELECT pg_backend_pid()"))
    await db_session.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
    depois = time.time() + 300
    monkeypatch.setattr(pool_base, "time", SimpleNamespace(time=lambda: depois))

    try:
        async with engine.connect() as conn:
            assert await conn.scalar(text("SELECT 1")) == 1
    finally:
        await engine.dispose()
