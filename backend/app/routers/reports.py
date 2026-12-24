from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Category, Transaction, User
from app.security import get_current_user

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/summary")
async def summary(
    date_from: Annotated[date, Query(alias="from")],
    date_to: Annotated[date, Query(alias="to")],
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    query = (
        select(Category.name, Transaction.type, func.sum(Transaction.amount))
        .join(Category, Category.id == Transaction.category_id)
        .where(
            Transaction.user_id == user.id,
            Transaction.deleted_at.is_(None),
            Transaction.transaction_date.between(date_from, date_to),
        )
        .group_by(Category.id, Category.name, Transaction.type)
    )
    totals = {"income": 0, "expense": 0}
    by_category = []
    for name, trx_type, total in await session.execute(query):
        totals[trx_type] += int(total)
        by_category.append({"category": name, "type": trx_type, "total": int(total)})
    return {
        **totals,
        "balance": totals["income"] - totals["expense"],
        "by_category": by_category,
    }
