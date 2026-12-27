import logging
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import rag as rag_service
from app.config import settings
from app.db import SessionLocal, get_session
from app.models import Document, User
from app.schemas import DocumentIn, DocumentOut, QueryIn, QueryOut
from app.security import get_current_user

router = APIRouter(prefix="/rag", tags=["rag"])
logger = logging.getLogger(__name__)
MAX_BYTES = 200_000


def require_llm():
    if not settings.llm_api_key:
        raise HTTPException(503, "LLM_API_KEY belum diisi")


async def index_document(user_id: int, doc_id: str, text: str) -> None:
    status = "failed"
    try:
        async with rag_service.write_locks[user_id]:
            rag = await rag_service.get_rag(user_id)
            # nama file dibuat unik karena LightRAG menganggap nama yang sama sebagai duplikat
            await rag.ainsert(text, ids=doc_id, file_paths=f"{doc_id}.txt")
            found = await rag.aget_docs_by_ids(doc_id)
        info = found.get(doc_id)
        # storage PostgreSQL mengembalikan dict, storage lain mengembalikan objek
        get = (
            info.get if isinstance(info, dict) else lambda key: getattr(info, key, None)
        )
        if info is not None and get("status") == "processed":
            status = "ready"
        else:
            logger.error("Indexing %s gagal: %s", doc_id, info and get("error msg"))
    except Exception:
        logger.exception("Indexing %s gagal", doc_id)
    async with SessionLocal() as session:
        document = await session.get(Document, doc_id)
        if document:
            document.status = status
            await session.commit()


async def add_document(
    user: User, data: DocumentIn, tasks: BackgroundTasks, session: AsyncSession
) -> Document:
    document = Document(
        id=f"doc-{uuid4().hex}", user_id=user.id, title=data.title, status="processing"
    )
    session.add(document)
    await session.commit()
    tasks.add_task(index_document, user.id, document.id, data.text)
    return document


@router.post(
    "/documents",
    response_model=DocumentOut,
    status_code=202,
    dependencies=[Depends(require_llm)],
)
async def create_document(
    data: DocumentIn,
    tasks: BackgroundTasks,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    return await add_document(user, data, tasks, session)


@router.post(
    "documents/file",
    response_model=DocumentOut,
    status_code=202,
    dependencies=[Depends(require_llm)],
)
async def upload_document(
    file: UploadFile,
    tasks: BackgroundTasks,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    name = file.filename or ""
    if not name.lower().endswith((".txt", ".md")):
        raise HTTPException(415, "Hanya file .txt atau .md")
    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "File maksimal 200 KB")
    try:
        data = DocumentIn(title=name[-200], text=content.decode("utf-8"))
    except ValueError:
        raise HTTPException(422, "File harus teks UTF-8, minimal 20 karakter")
    return await add_document(user, data, tasks, session)


@router.get("/documents", response_model=list[DocumentOut])
async def list_documents(
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    query = (
        select(Document)
        .where(Document.user_id == user.id)
        .order_by(Document.created_at.desc())
    )
    return (await session.scalars(query)).all()


@router.delete(
    "/documents/{doc_id}", status_code=204, dependencies=[Depends(require_llm)]
)
async def delete_document(
    doc_id: str,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    document = await session.get(Document, doc_id)
    if document is None or document.user_id != user.id:
        raise HTTPException(404, "Dokumen tidak ditemukan")
    if document.status == "processing" and rag_service.write_locks[user.id].locked():
        raise HTTPException(409, "Dokumen masih diproses")
    async with rag_service.write_locks[user.id]:
        rag = await rag_service.get_rag(user.id)
        result = await rag.adelete_by_doc_id(doc_id)
    if result.status not in ("success", "not_found"):
        raise HTTPException(409, "Dokumen belum bisa dihapus, coba lagi")
    await session.delete(document)
    await session.commit()


@router.post("/query", response_model=QueryOut, dependencies=[Depends(require_llm)])
async def query_documents(
    data: QueryIn,
    user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_session)],
):
    documents = (
        await session.scalars(select(Document).where(Document.user_id == user.id))
    ).all()
    titles = {f"{d.id}.txt": d.title for d in documents if d.status == "ready"}
    if not titles:
        return QueryOut(
            answer="Belum ada dokumen yang siap. Unggah dokumen terlebih dahulu",
            sources=[],
        )
    try:
        answer, files = await rag_service.ask(user.id, data.question)
    except Exception:
        logger.exception("Query RAG gagal")
        raise HTTPException(502, "Layanan AI gagal merespons, coba lagi")
    return QueryOut(
        answer=answer, sources=sorted({titles[f] for f in files if f in titles})
    )
