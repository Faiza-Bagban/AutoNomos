import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings

settings = get_settings()

logging.basicConfig(level=settings.log_level)

Path(settings.chroma_persist_dir).mkdir(parents=True, exist_ok=True)
Path(settings.checkpoint_db_path).parent.mkdir(parents=True, exist_ok=True)

app = FastAPI(
    title="AutoNomos Research Copilot API",
    version="0.1.0",
    description="Multi-agent LangGraph orchestrator: Lit Scout, Experiment Designer, "
    "Code Generator, Critic, Writer.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/")
async def root() -> dict:
    return {"name": "AutoNomos API", "docs": "/docs"}
