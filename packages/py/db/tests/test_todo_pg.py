"""The todo accessors against a live Postgres migrated to ``heads``.

The same contract as the other ``*_pg.py`` suites: ``RUN_PG_CONTRACT=1`` plus a reachable
``DATABASE_URL`` (``bunx nx run db:test-pg-contract``); skipped otherwise. It migrates a
throwaway database and runs every accessor through it, so what it proves is the round trip
model → migration → accessor, not just that the functions type-check.
"""

import asyncio
import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import env.db
import pytest
from alembic import command
from alembic.config import Config
from db.accessors.todo import create_todo, delete_todo, list_todos, set_todo_done
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")

PROJECT = Path(__file__).resolve().parents[1]


async def _admin(statement: str) -> None:
    engine = create_async_engine(env.db.env.async_database_url, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            await connection.execute(text(statement))
    finally:
        await engine.dispose()


@pytest.fixture
def maker(monkeypatch: pytest.MonkeyPatch) -> Iterator[async_sessionmaker[AsyncSession]]:
    """A session factory on a throwaway database migrated to ``heads``, dropped again on the way out."""
    name = f"todos_{uuid.uuid4().hex[:12]}"
    asyncio.run(_admin(f'CREATE DATABASE "{name}"'))
    url = make_url(env.db.env.async_database_url).set(database=name).render_as_string(hide_password=False)
    config = Config(str(PROJECT / "alembic.ini"))
    config.set_main_option("script_location", str(PROJECT / "src" / "db" / "migrations"))
    config.set_main_option("prepend_sys_path", str(PROJECT / "src"))
    monkeypatch.setattr(env.db.env, "database_url", url)
    command.upgrade(config, "heads")
    scratch = create_async_engine(url)
    try:
        yield async_sessionmaker(scratch, expire_on_commit=False, autoflush=False)
    finally:
        asyncio.run(scratch.dispose())
        # Undo first: `_admin` connects through `env.db.env`, which must point at the original
        # database again, or Postgres refuses to drop the scratch one it is connected to.
        monkeypatch.undo()
        asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


async def test_todo_accessors_round_trip(maker: async_sessionmaker[AsyncSession]) -> None:
    async with maker() as session:
        created = await create_todo(session, title="Acheter du pain")
        assert created.done is False
        assert created.title == "Acheter du pain"

        listed = await list_todos(session)
        assert [todo.id for todo in listed] == [created.id]

        toggled = await set_todo_done(session, todo_id=created.id, done=True)
        assert toggled is not None and toggled.done is True
        assert [todo.done for todo in await list_todos(session)] == [True]

        assert await delete_todo(session, todo_id=created.id) is True
        assert await list_todos(session) == []
        # A second delete of the same id: gone is gone, not an error.
        assert await delete_todo(session, todo_id=created.id) is False
        # Toggling an unknown id reports "not found" as None, not an exception.
        assert await set_todo_done(session, todo_id=uuid.uuid4(), done=False) is None
