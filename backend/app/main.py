from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db import engine
from app.rag import close_rags
from app.routers import ai, auth, categories, rag, reports, transactions


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await close_rags()
    await engine.dispose()


app = FastAPI(title="API Keuangan", lifespan=lifespan)
for module in (auth, categories, reports, transactions, rag, ai):
    app.include_router(module.router, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok"}
