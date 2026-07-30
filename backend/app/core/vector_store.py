"""Local, persistent vector store for retrieved literature (Chroma, no API key/cost).

Chroma's bundled default embedding function (a small local ONNX MiniLM model,
downloaded once then cached) runs entirely offline, so this has zero external cost.
"""

import logging

import chromadb

from app.schemas.state import Paper

logger = logging.getLogger(__name__)

_COLLECTION_NAME = "papers"


def _paper_id(paper: Paper) -> str:
    return paper["url"] or paper["title"]


def store_papers(persist_dir: str, papers: list[Paper]) -> None:
    """Upserts papers into the local Chroma collection, keyed by URL (title as a
    fallback), so literature found by Lit Scout persists across runs instead of
    being fetched and discarded every time. Best-effort by design: this is a
    persistence nicety the rest of the pipeline doesn't depend on, so callers
    should catch failures here and degrade gracefully rather than fail the run.
    """
    if not papers:
        return

    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_or_create_collection(_COLLECTION_NAME)
    collection.upsert(
        ids=[_paper_id(paper) for paper in papers],
        documents=[f"{paper['title']}\n\n{paper['abstract']}" for paper in papers],
        metadatas=[
            {
                "title": paper["title"],
                "source": paper["source"],
                "published": paper["published"],
                "url": paper["url"],
            }
            for paper in papers
        ],
    )
