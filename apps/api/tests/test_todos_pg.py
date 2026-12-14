"""The todo routes against a live Postgres: the CRUD round trip the page runs.

Same convention as the other ``*_pg.py`` suites — ``RUN_PG_CONTRACT=1`` plus a reachable
``DATABASE_URL``, skipped otherwise. The app is built against a throwaway database migrated to
``heads``: the routes then prove list/create/toggle/delete end to end, including the 404s the
page has to survive (a double delete, a toggle on a deleted id).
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
from conftest import build_app
from db import dispose_engine
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

pytestmark = pytest.mark.skipif(not os.getenv("RUN_PG_CONTRACT"), reason="RUN_PG_CONTRACT is not set")

DB_PROJECT = Path(__file__).resolve().parents[3] / "packages" / "py" / "db"


async def _admin(statement: str) -> None:
    engine = create_async_engine(env.db.env.async_database_url, isolation_level="AUTOCOMMIT")
    try:
        async with engine.connect() as connection:
            await connection.execute(text(statement))
    finally:
        await engine.dispose()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    """An app whose database is a throwaway migrated to ``heads``, dropped again on the way out."""
    name = f"api_todos_{uuid.uuid4().hex[:12]}"
    asyncio.run(_admin(f'CREATE DATABASE "{name}"'))
    url = make_url(env.db.env.async_database_url).set(database=name).render_as_string(hide_password=False)
    config = Config(str(DB_PROJECT / "alembic.ini"))
    config.set_main_option("script_location", str(DB_PROJECT / "src" / "db" / "migrations"))
    config.set_main_option("prepend_sys_path", str(DB_PROJECT / "src"))
    monkeypatch.setattr(env.db.env, "database_url", url)
    command.upgrade(config, "heads")
    # A previous test in this process may have built the engine against the original database;
    # the app under test must reach only the throwaway one.
    asyncio.run(dispose_engine())
    # Inside the `with`, every request shares one portal loop: the engine's pooled connections
    # must never hop between event loops, which asyncpg answers with a RuntimeError.
    with TestClient(build_app()) as test_client:
        try:
            yield test_client
        finally:
            asyncio.run(dispose_engine())
            monkeypatch.undo()
            asyncio.run(_admin(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))


def test_the_todo_crud_round_trip(client: TestClient) -> None:
    created = client.post("/api/todos", json={"title": "Acheter du pain"})
    assert created.status_code == 201, created.text
    todo = created.json()
    assert todo["title"] == "Acheter du pain"
    assert todo["done"] is False

    listed = client.get("/api/todos")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [todo["id"]]

    toggled = client.patch(f"/api/todos/{todo['id']}", json={"done": True})
    assert toggled.status_code == 200, toggled.text
    assert toggled.json()["done"] is True

    deleted = client.delete(f"/api/todos/{todo['id']}")
    assert deleted.status_code == 204
    assert client.get("/api/todos").json() == []


def test_missing_todos_answer_404(client: TestClient) -> None:
    unknown = uuid.uuid4()

    toggled = client.patch(f"/api/todos/{unknown}", json={"done": True})
    assert toggled.status_code == 404

    deleted = client.delete(f"/api/todos/{unknown}")
    assert deleted.status_code == 404

    created = client.post("/api/todos", json={"title": "Une tâche"})
    assert created.status_code == 201
    assert client.delete(f"/api/todos/{created.json()['id']}").status_code == 204
    # The second delete races the first one back: "already gone" is an answer, not a crash.
    assert client.delete(f"/api/todos/{created.json()['id']}").status_code == 404
