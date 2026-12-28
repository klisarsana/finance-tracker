"""Query keuangan yang dipakai bersama oleh endpoint laporan dan asisten AI"""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Transaction


def _filters(user_id: int, date_from: date, date_to: date):
    return (
        Transaction.user_id == user_id,
        Transaction.deleted_at.is_(None),
        Transaction.transaction_date.between(date_from, date_to),
    )


async def get_summary(
    session: AsyncSession, user_id: int, date_from: date, date_to: date
) -> dict:
    query = (
        select(Category.name, Transaction.type, func.sum(Transaction.amount))
        .join(Category, Category.id == Transaction.category_id)
        .where(*_filters(user_id, date_from, date_to))
        .group_by(Category.id, Category.name, Transaction.type)
        .order_by(func.sum(Transaction.amount).desc())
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


async def get_largest(
    session: AsyncSession,
    user_id: int,
    date_from: date,
    date_to: date,
    trx_type: str,
    limit: int,
) -> list[dict]:
    query = (
        select(
            Transaction.transaction_date,
            Category.name,
            Transaction.amount,
            Transaction.note,
        )
        .join(Category, Category.id == Transaction.category_id)
        .where(*_filters(user_id, date_from, date_to), Transaction.type == trx_type)
        .order_by(Transaction.amount.desc())
        .limit(limit)
    )
    return [
        {"date": day.isoformat(), "category": name, "amount": amount, "note": note}
        for day, name, amount, note in await session.execute(query)
    ]
