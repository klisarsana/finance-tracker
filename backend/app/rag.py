"""Pembungkus LightRAG: satu instance per pengguna (workspace terpisah), semua data di PostgreSQL."""

import asyncio
import os
import re
from collections import defaultdict

import numpy as np
from lightrag import LightRAG, QueryParam
from lightrag.llm.openai import openai_complete_if_cache
from lightrag.utils import wrap_embedding_func_with_attrs
from openai import AsyncOpenAI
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


async def llm_func(prompt, system_prompt=None, history_messages=None, **kwargs):
    return await openai_complete_if_cache(
        settings.llm_model,
        prompt,
        system_prompt=system_prompt,
        history_messages=history_messages or [],
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        **kwargs,
    )


def _embedding_func():
    client = AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)

    @wrap_embedding_func_with_attrs(
        embedding_dim=settings.embedding_dim,
        max_token_size=2048,
        model_name=settings.embedding_model,
    )
    async def func(texts, **kwargs):
        response = await client.embeddings.create(
            model=settings.embedding_model,
            input=texts,
            dimensions=settings.embedding_dim,
        )
        # Gemini mengosongkan index 0, jadi None dianggap 0
        data = sorted(response.data, key=lambda item: item.index or 0)
        return np.array([item.embedding for item in data], dtype=np.float32)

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


def clean_answer(text: str) -> str:
    # buang blok daftar referensi dan penanda [1] buatan LightRAG
    text = re.split(r"\n#{1,6}\s*(?:References|Referensi)\b", text)[0]
    return re.sub(r"\s*\[\d+(?:,\s*\d+)*\]", "", text).strip()


async def ask(user_id: int, question: str) -> tuple[str, list[str]]:
    rag = await get_rag(user_id)
    result = await rag.aquery_llm(
        question,
        param=QueryParam(mode="mix", enable_rerank=False, include_references=True),
    )
    if result.get("status") == "failure":
        return "Saya tidak menemukan inforamsi itu di dokumenmu", []
    references = result.get("data", {}).get("references", [])
    return clean_answer(result["llm_response"]["content"]), [
        ref["file_path"] for ref in references
    ]


async def close_rags() -> None:
    for rag in _rags.values():
        await rag.finalize_storages()
    _rags.clear()
