"""The ``todos`` table: the todo list this app owns.

The base package's model loader imports every sibling module, so appearing here registers the
table on the shared ``SQLModel.metadata`` for Alembic autogenerate; no list anywhere names it.
"""

import uuid
from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(UTC)


class Todo(SQLModel, table=True):
    """One todo item: a short title and whether it is done.

    ``updated_at`` moves on every write through ``onupdate``, so the API can order and audit
    without the caller remembering to touch it.
    """

    __tablename__ = "todos"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    title: str = Field(max_length=200)
    done: bool = Field(default=False)
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now, sa_column_kwargs={"onupdate": _now})
