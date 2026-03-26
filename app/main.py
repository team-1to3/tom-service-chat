import logging

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from app import models  # noqa: F401
from app.database import Base, engine
from app.middleware import RequestIdMiddleware
from app.routers import chat

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="TOM Chat Service API",
    description="Browser-facing chat relay between TOM clients and TOM Aegra runtime",
    version="0.1.0",
)

app.add_middleware(RequestIdMiddleware)
app.include_router(chat.router, prefix="/api/chat", tags=["chat"])

Instrumentator().instrument(app).expose(app, endpoint="/metrics")


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/")
def root():
    return {"service": "tom-service-chat", "version": "0.1.0"}
