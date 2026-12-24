def test_tanpa_token_ditolak(client):
    assert client.get("/api/v1/transactions").status_code == 401


def test_ringkasan_dan_isolasi_data(client, new_user):
    a, b = new_user(), new_user()
    category = client.post(
        "/api/v1/categories", headers=a, json={"name": "Gaji", "type": "income"}
    ).json()
    body = {
        "category_id": category["id"],
        "amount": 50000,
        "transaction_date": "2026-12-10",
    }
    res = client.post("/api/v1/transactions", headers=a, json=body)
    assert res.status_code == 201
    trx_id = res.json()["id"]

    url = "/api/v1/reports/summary?from=2026-12-01&to=2026-12-31"
    assert client.get(url, headers=a).json()["balance"] == 50000

    # Pengguna B tidak boleh melihat atau menyentuh data A
    assert client.get("/api/v1/transactions", headers=b).json() == []
    assert client.post("/api/v1/transactions", headers=b, json=body).status_code == 404
    assert client.delete(f"/api/v1/transactions/{trx_id}", headers=b).status_code == 404
