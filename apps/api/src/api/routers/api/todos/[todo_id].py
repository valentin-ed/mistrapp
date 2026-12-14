"""One todo, by id: toggle it, delete it.

The file name's brackets are the URL's braces (``[todo_id]`` → ``{todo_id}``), so the module serves
``/api/todos/{todo_id}`` and the path parameter is the file's name. A todo that no longer exists
answers 404 — the client races itself when it double-deletes, and a plain "gone" is what it can
handle.
"""

import uuid

from db.accessors.todo import delete_todo, set_todo_done
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from ._session import get_session
from .route import TodoOut

router = APIRouter()


class TodoUpdate(BaseModel):
    """What can change on an existing todo: only whether it is done."""

    done: bool


@router.patch(
    "",
    operation_id="update_todo",
    summary="Mark a todo done or not done",
)
async def update(
    todo_id: uuid.UUID, todo_in: TodoUpdate, session: AsyncSession = Depends(get_session)
) -> TodoOut:
    """Flip ``done``; 404 when the id names no todo (it may be deleted already)."""
    todo = await set_todo_done(session, todo_id=todo_id, done=todo_in.done)
    if todo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Todo not found")
    return TodoOut.model_validate(todo.model_dump())


@router.delete(
    "",
    operation_id="delete_todo",
    summary="Delete a todo",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete(todo_id: uuid.UUID, session: AsyncSession = Depends(get_session)) -> None:
    """Delete the todo; 404 when the id names no todo, so "already gone" is an answer, not a crash."""
    if not await delete_todo(session, todo_id=todo_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Todo not found")
