from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Transaction, User
from app.routers.categories import owned_category
from app.schemas import TransactionIn, TransactionOut, TransactionUpdate, TrxType
from app.security import get_current_user

router = APIRouter(prefix="/transactions", tags=["transactions"])


async def owned_transaction(session, trx_id: int, user_id: int) -> Transaction:
    trx = await session.get(Transaction, trx_id)
    if trx is None or trx.user_id != user_id or trx.deleted_at is not None:
        raise HTTPException(404, "Transaksi tidak ditemukan")
    return trx


@router.get("", response_model=list[TransactionOut])
async def list_transactions(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
    date_from: date | None = None,
    date_to: date | None = None,
    trx_type: Annotated[TrxType | None, Query(alias="type")] = None,
    category_id: int | None = None,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    query = select(Transaction).where(
        Transaction.user_id == user.id, Transaction.deleted_at.is_(None)
    )
    if date_from:
        query = query.where(Transaction.transaction_date >= date_from)
    if date_to:
        query = query.where(Transaction.transaction_date <= date_to)
    if trx_type:
        query = query.where(Transaction.type == trx_type)
    if category_id is not None:
        query = query.where(Transaction.category_id == category_id)
    query = query.order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
    return (await session.scalars(query.limit(limit).offset(offset))).all()


@router.post("", response_model=TransactionOut, status_code=201)
async def create_transaction(
    data: TransactionIn,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    category = await owned_category(session, data.category_id, user.id)
    trx = Transaction(user_id=user.id, type=category.type, **data.model_dump())
    session.add(trx)
    await session.commit()
    return trx


@router.patch("/{trx_id}", response_model=TransactionOut)
async def update_transaction(
    trx_id: int,
    data: TransactionUpdate,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    trx = await owned_transaction(session, trx_id, user.id)
    changes = data.model_dump(exclude_unset=True)
    if "category_id" in changes:
        category = await owned_category(session, changes["category_id"], user.id)
        trx.type = category.type
    for key, value in changes.items():
        setattr(trx, key, value)
    await session.commit()
    return trx


@router.delete("/{trx_id}", status_code=204)
async def delete_transaction(
    trx_id: int,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    trx = await owned_transaction(session, trx_id, user.id)
    trx.deleted_at = datetime.now(UTC)
    await session.commit()
