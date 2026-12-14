"""The todo routes: discovery, validation and error shape, without a database.

The full CRUD against a live Postgres lives in ``test_todos_pg.py``; what this file pins is the
contract the web client compiles against — the paths exist, the operation ids are the ones the
generated SDK names its functions after — and that FastAPI's validation answers 422 before a
handler could touch a session: a refused body, an over-long title, a malformed path id.
"""

import pytest
from conftest import build_app
from fastapi import FastAPI
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient


@pytest.fixture
def app() -> FastAPI:
    return build_app()


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def test_the_todo_paths_are_discovered(app: FastAPI) -> None:
    # `include_router` defers the tree into an `_IncludedRouter` (FastAPI 0.143+), so the flat
    # `app.routes` shows only the docs routes; `iter_route_contexts` is the sanctioned walk.
    paths = {context.path for context in iter_route_contexts(app.routes) if context.path is not None}
    assert "/api/todos" in paths
    assert "/api/todos/{todo_id}" in paths


def test_operation_ids_name_the_generated_client_functions(app: FastAPI) -> None:
    operations = {
        method_spec["operationId"]
        for path_spec in app.openapi()["paths"].values()
        for method_spec in path_spec.values()
        if isinstance(method_spec, dict) and "operationId" in method_spec
    }
    assert {"list_todos", "create_todo", "update_todo", "delete_todo"} <= operations


def test_an_empty_title_is_refused(client: TestClient) -> None:
    res = client.post("/api/todos", json={"title": ""})
    assert res.status_code == 422


def test_a_whitespace_only_title_is_refused(client: TestClient) -> None:
    # Blank is empty for a person: a todo of spaces is invisible in the list, so it is not created.
    res = client.post("/api/todos", json={"title": "   \n\t"})
    assert res.status_code == 422


def test_an_over_long_title_is_refused(client: TestClient) -> None:
    res = client.post("/api/todos", json={"title": "x" * 201})
    assert res.status_code == 422


def test_a_malformed_todo_id_is_refused_not_crashed(client: TestClient) -> None:
    res = client.patch("/api/todos/not-a-uuid", json={"done": True})
    assert res.status_code == 422

    res = client.delete("/api/todos/not-a-uuid")
    assert res.status_code == 422
