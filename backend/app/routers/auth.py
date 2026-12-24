from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import User
from app.schemas import RegisterIn, TokenOut, UserOut
from app.security import DUMMY_HASH, create_access_token, password_hash

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=201)
async def register(
    data: RegisterIn, session: Annotated[AsyncSession, Depends(get_session)]
):
    user = User(
        email=data.email.lower(), password_hash=password_hash.hash(data.password)
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(409, "Email sudah terdaftar")
    return user


@router.post("/login", response_model=TokenOut)
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    query = select(User).where(User.email == form.username.lower())
    user = await session.scalar(query)
    # tetap verifikasi walau user tidak ada, agar waktu responnya mirip
    stored = user.password_hash if user else DUMMY_HASH
    if not password_hash.verify(form.password, stored) or user is None:
        raise HTTPException(401, "Email atau password salah")
    return TokenOut(access_token=create_access_token(user.id))
