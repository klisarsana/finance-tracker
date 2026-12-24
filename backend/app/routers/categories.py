from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Category, User
from app.schemas import CategoryIn, CategoryOut, CategoryUpdate
from app.security import get_current_user

router = APIRouter(prefix="/categories", tags=["categories"])


async def owned_category(session, category_id: int, user_id: int) -> Category:
    category = await session.get(Category, category_id)
    if category is None or category.user_id != user_id:
        raise HTTPException(404, "Kategori tidak ditemukan")
    return category


async def save(session, message: str):
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(409, message)


@router.get("", response_model=list[CategoryOut])
async def list_categories(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    query = select(Category).where(Category.user_id == user.id).order_by(Category.name)
    return (await session.scalars(query)).all()


@router.post("", response_model=CategoryOut, status_code=201)
async def create_category(
    data: CategoryIn,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    category = Category(user_id=user.id, **data.model_dump())
    session.add(category)
    await save(session, "Kategori sudah ada")
    return category


@router.patch("/{category_id}", response_model=CategoryOut)
async def update_category(
    category_id: int,
    data: CategoryUpdate,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    category = await owned_category(session, category_id, user.id)
    category.name = data.name
    await save(session, "Kategori sudah ada")


@router.delete("/{category_id}", status_code=204)
async def delete_category(
    category_id: int,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    category = await owned_category(session, category_id, user.id)
    await session.delete(category)
    await save(session, "Kategori masih dipakai transaksi")
