"""Pembungkus LightRAG: satu instance per pengguna (workspace terpisah), semua data di PostgreSQL."""

import asyncio
import os
from collections import defaultdict
from functools import partial

from lightrag import LightRAG, QueryParam
from lightrag.llm.openai import openai_complete_if_cache, openai_embed
from lightrag.utils import wrap_embedding_func_with_attrs
from sqlalchemy.engine import make_url

from app.config import settings

_rags: dict[int, LightRAG] = {}
_init_lock = asyncio.Lock()
write_locks: defaultdict[int, asyncio.Lock] = defaultdict(asyncio.Lock)


def _set_progress_env() -> None:
    """LightRAG membaca koneksi dari env POSTGRES_*, jadi turunkan dari DATABSE_URL"""
    url = make_url(settings.database_url_unpooled or settings.database_url)
    os.environ.update(
        POSTGRES_HOST=url.host or "localhost",
        POSTGRES_PORT=str(url.port or 5432),
        POSTGRES_USER=url.username or "",
        POSTGRES_PASSWORD=url.password or "",
        POSTGRES_DATABASE=url.database or "",
    )


async def llm_func(prompt, system_prompt=None, history_message=None, **kwargs):
    return await openai_complete_if_cache(
        settings.llm_model,
        prompt,
        system_prompt=system_prompt,
        history_messages=history_message or [],
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        **kwargs,
    )


def _embedding_func():
    embed = partial(
        openai_embed.func,
        model=settings.embedding_model,
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        embedding_dim=settings.embedding_dim,
    )

    @wrap_embedding_func_with_attrs(
        embedding_dim=settings.embedding_dim,
        max_token_size=2048,
        model_name=settings.embedding_model,
    )
    async def func(texts, **kwargs):
        return await embed(texts)

    return func


async def get_rag(user_id: int) -> LightRAG:
    async with _init_lock:
        if user_id not in _rags:
            _set_progress_env()
            rag = LightRAG(
                working_dir=settings.rag_working_dir,
                workspace=f"user_{user_id}",
                llm_model_func=llm_func,
                llm_model_name=settings.llm_model,
                embedding_func=_embedding_func(),
                kv_storage="PGKVStorage",
                vector_storage="PGVectorStorage",  # tidak butuh ekstensi Apache AGE
                graph_storage="PGTableGraphStorage",
                llm_model_max_async=2,  # Hemat kuota gratis
            )
            await rag.initialize_storages()
            _rags[user_id] = rag
        return _rags[user_id]


async def ask(user_id: int, question: str) -> tuple[str, list[str]]:
    rag = await get_rag(user_id)
    result = await rag.aquery_llm(
        question,
        param=QueryParam(mode="mix", enable_rerank=False, include_references=True),
    )
    if result.get("status") == "failure":
        return "Saya tidak menemukan inforamsi itu di dokumenmu", []
    references = result.get("data", {}).get("references", [])
    return result["llm_response"]["content"], [ref["file_path"] for ref in references]


async def close_rags() -> None:
    for rag in _rags.values():
        await rag.finalize_storages()
    _rags.clear()
