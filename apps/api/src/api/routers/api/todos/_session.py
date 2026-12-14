"""The session dependency the todo routes run on: one request, one session, closed with it."""

from collections.abc import AsyncIterator

from db.engine import get_session_maker
from sqlalchemy.ext.asyncio import AsyncSession


async def get_session() -> AsyncIterator[AsyncSession]:
    """Yield a session scoped to the request; the pool keeps its connections."""
    async with get_session_maker()() as session:
        yield session
