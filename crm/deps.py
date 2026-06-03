from fastapi import Cookie, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from crm.auth import get_admin_from_cookie
from db.session import async_session_maker


class NeedsLoginException(Exception):
    pass


async def require_admin(request: Request, crm_token: str = Cookie(default=None)):
    admin = get_admin_from_cookie(crm_token)
    if not admin:
        raise NeedsLoginException()
    return admin


async def get_db():
    async with async_session_maker() as session:
        yield session
