import os
from uuid import uuid4

import pytest
from dotenv import dotenv_values
from dotenv.main import load_dotenv

load_dotenv(".env.test", override=True)

test_env = dotenv_values(".env.test")
if not test_env.get("DATABASE_URL"):
    raise RuntimeError("Isi .env.test terlebih dahulu")
    os.environ.update(
        {key: value for key, value in test_env.items() if value is not None}
    )

from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def new_user(client):
    def make():
        email = f"{uuid4().hex}@example.com"
        body = {"email": email, "password": "rahasia123"}
        assert client.post("/api/v1/auth/register", json=body).status_code == 201
        res = client.post(
            "/api/v1/auth/login", data={"username": email, "password": "rahasia123"}
        )
        return {"Authorization": f"Bearer {res.json()['access_token']}"}

    return make
