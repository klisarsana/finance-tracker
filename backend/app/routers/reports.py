from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.finance import get_summary
from app.models import User
from app.security import get_current_user

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/summary")
async def summary(
    date_from: Annotated[date, Query(alias="from")],
    date_to: Annotated[date, Query(alias="to")],
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    return await get_summary(session, user.id, date_from, date_to)
