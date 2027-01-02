import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app import assistant
from app.db import get_session
from app.models import User
from app.routers.rag import require_llm
from app.schemas import AskIn, AskOut
from app.security import get_current_user

router = APIRouter(prefix="/ai", tags=["ai"])
logger = logging.getLogger(__name__)


@router.post("/ask", response_model=AskOut, dependencies=[Depends(require_llm)])
async def ask_finance(
    data: AskIn,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    try:
        answer, used = await assistant.ask(session, user.id, data.question)
    except Exception:
        logger.exception("Tanya keuangan gagal")
        raise HTTPException(502, "Layanan AI gagal merespons, coba lagi")
    return AskOut(answer=answer, used=used)
