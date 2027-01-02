"""Alur tool calling dengan LLM tiruan, jadi tidak memakai kuota API."""

import json
from types import SimpleNamespace

from openai.types.chat import ChatCompletionMessage

from app import assistant
from app.config import settings


class FakeClient:
    """Putaran 1 meminta get_summary, putaran 2 menjawab dari hasil fungsi."""

    def __init__(self):
        self.chat = SimpleNamespace(completions=self)

    async def create(self, messages, **kwargs):
        if messages[-1]["role"] == "tool":
            total = json.loads(messages[-1]["content"])["expense"]
            assert messages[-2]["tool_calls"][0]["extra_content"] == {
                "signature": "abc"
            }
            message = ChatCompletionMessage(role="assistant", content=f"Total {total}")
        else:
            args = '{"date_from": "2026-12-01", "date_to": "2026-12-31"}'
            call = {
                "id": "call-1",
                "type": "function",
                "function": {"name": "get_summary", "arguments": args},
                "extra_content": {"signature": "abc"},
            }
            message = ChatCompletionMessage.model_validate(
                {"role": "assistant", "tool_calls": [call]}
            )
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def add_expense(client, headers, amount):
    body = {"name": "Makan", "type": "expense"}
    category = client.post("/api/v1/categories", headers=headers, json=body).json()
    trx = {
        "category_id": category["id"],
        "amount": amount,
        "transaction_date": "2026-12-10",
    }
    assert (
        client.post("/api/v1/transactions", headers=headers, json=trx).status_code
        == 201
    )


def test_tanya_keuangan_hanya_memakai_data_sendiri(client, new_user, monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "palsu")
    monkeypatch.setattr(assistant, "get_client", FakeClient)
    a, b = new_user(), new_user()
    add_expense(client, a, 25000)
    add_expense(client, b, 90000)

    res = client.post(
        "/api/v1/ai/ask", headers=a, json={"question": "Pengeluaran bulan ini?"}
    )
    assert res.status_code == 200, res.text
    assert res.json()["answer"] == "Total 25000"
    assert res.json()["used"][0]["tool"] == "get_summary"
