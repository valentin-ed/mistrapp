"""The ``todos`` table's accessors: the only code that reads or writes a ``Todo`` row.

Hosts (the API routes) call these and stay free of ORM queries. Each function commits, so a
caller's unit of work is the function call: no leaked transactions across requests.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.todo import Todo


async def list_todos(session: AsyncSession) -> list[Todo]:
    """Every todo, oldest first: creation order is the order the page shows."""
    result = await session.execute(select(Todo).order_by(Todo.created_at))
    return list(result.scalars().all())


async def create_todo(session: AsyncSession, *, title: str) -> Todo:
    """Persist a new, not-done todo."""
    todo = Todo(title=title)
    session.add(todo)
    await session.commit()
    await session.refresh(todo)
    return todo


async def set_todo_done(session: AsyncSession, *, todo_id: uuid.UUID, done: bool) -> Todo | None:
    """Flip a todo's ``done``; ``None`` when the id names no row, not an exception."""
    todo = await session.get(Todo, todo_id)
    if todo is None:
        return None
    todo.done = done
    session.add(todo)
    await session.commit()
    await session.refresh(todo)
    return todo


async def delete_todo(session: AsyncSession, *, todo_id: uuid.UUID) -> bool:
    """Delete a todo; ``False`` when the id names no row, so "already gone" is not an error."""
    todo = await session.get(Todo, todo_id)
    if todo is None:
        return False
    await session.delete(todo)
    await session.commit()
    return True
