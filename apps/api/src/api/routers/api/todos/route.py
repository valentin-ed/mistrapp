"""The todo collection: list it, add to it.

Mounted at ``/api/todos`` (the directory is the segment, ``route`` the index). The operation ids
are the generated web client's function names, so they are part of the client's contract: renaming
one renames the SDK the app calls.
"""

import uuid
from datetime import datetime

from db.accessors.todo import create_todo, list_todos
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from ._session import get_session

router = APIRouter()


class TodoCreate(BaseModel):
    """A new todo: one line of text, blank refused — whitespace only is blank for a person."""

    title: str = Field(min_length=1, max_length=200)

    @field_validator("title")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("blank")
        return value


class TodoOut(BaseModel):
    """A todo as the client sees it."""

    id: uuid.UUID
    title: str
    done: bool
    created_at: datetime
    updated_at: datetime


@router.get("", operation_id="list_todos", summary="List every todo, oldest first")
async def list_all(session: AsyncSession = Depends(get_session)) -> list[TodoOut]:
    """The whole list in creation order, which is the order the page shows."""
    return [TodoOut.model_validate(todo.model_dump()) for todo in await list_todos(session)]


@router.post(
    "",
    operation_id="create_todo",
    summary="Create a todo",
    status_code=status.HTTP_201_CREATED,
)
async def create(todo_in: TodoCreate, session: AsyncSession = Depends(get_session)) -> TodoOut:
    """Persist a new, not-done todo and answer it with its id and timestamps."""
    todo = await create_todo(session, title=todo_in.title)
    return TodoOut.model_validate(todo.model_dump())
