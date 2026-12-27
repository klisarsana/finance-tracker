"""Alur RAG dengan LLM dan embedding palsu, jadi tidak memakai kuota API."""

import numpy as np
from lightrag.utils import wrap_embedding_func_with_attrs

from app import rag
from app.config import settings


async def fake_llm(prompt, system_prompt=None, history_messages=None, **kwargs):
    everything = f"{system_prompt} {prompt}"
    if "high_level_keywords" in everything:
        return (
            '{"high_level_keywords": ["tutup toko"], "low_level_keywords": ["kunci"]}'
        )
    if "Knowledge Graph Specialist" in everything:
        return "<|COMPLETE|>"
    return "Kunci disimpan di laci kasir."


@wrap_embedding_func_with_attrs(
    embedding_dim=1536, max_token_size=2048, model_name="fake-embed"
)
async def fake_embed(texts, **kwargs):
    return np.ones((len(texts), 1536), dtype=np.float32)


def test_unggah_tanya_hapus_dan_isolasi(client, new_user, monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "palsu")
    monkeypatch.setattr(rag, "llm_func", fake_llm)
    monkeypatch.setattr(rag, "_embedding_func", lambda: fake_embed)
    a, b = new_user(), new_user()

    body = {
        "title": "SOP Tutup",
        "text": "Setelah toko tutup, kunci disimpan di laci kasir paling bawah.",
    }
    doc_id = client.post("/api/v1/rag/documents", headers=a, json=body).json()["id"]
    assert client.get("/api/v1/rag/documents", headers=a).json()[0]["status"] == "ready"

    question = {"question": "Di mana kunci disimpan setelah ditutup"}
    res = client.post("/api/v1/rag/query", headers=a, json=question).json()
    assert res == {"answer": "Kunci disimpan di laci kasir.", "sources": ["SOP Tutup"]}

    assert (
        client.post("/api/v1/rag/query", headers=b, json=question).json()["sources"]
        == []
    )
    assert (
        client.delete(f"/api/v1/rag/documents/{doc_id}", headers=b).status_code == 404
    )
    assert (
        client.delete(f"/api/v1/rag/documents/{doc_id}", headers=a).status_code == 204
    )
    assert client.get("/api/v1/rag/documents", headers=a).json() == []
