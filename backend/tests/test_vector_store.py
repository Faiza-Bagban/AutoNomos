from app.core.vector_store import store_papers
from app.schemas.state import Paper


def _paper(title: str, url: str = "") -> Paper:
    return Paper(
        title=title,
        authors=["A. Author"],
        abstract=f"Abstract for {title}",
        url=url or f"http://example.com/{title}",
        source="arxiv",
        published="2024",
    )


def test_store_papers_persists_and_is_queryable(tmp_path):
    import chromadb

    persist_dir = str(tmp_path)
    papers = [_paper("Graph Neural Networks"), _paper("Diffusion Models")]

    store_papers(persist_dir, papers)

    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_collection("papers")
    assert collection.count() == 2


def test_store_papers_upserts_by_url_without_duplicating(tmp_path):
    import chromadb

    persist_dir = str(tmp_path)
    paper = _paper("Graph Neural Networks", url="http://example.com/gnn")

    store_papers(persist_dir, [paper])
    store_papers(persist_dir, [paper])  # same URL again - should upsert, not duplicate

    client = chromadb.PersistentClient(path=persist_dir)
    collection = client.get_collection("papers")
    assert collection.count() == 1


def test_store_papers_is_a_noop_for_empty_list(tmp_path):
    # Must not create a collection/require an embedding model download when there's
    # nothing to store (e.g. a run where Lit Scout found zero papers).
    persist_dir = str(tmp_path)

    store_papers(persist_dir, [])

    import chromadb

    client = chromadb.PersistentClient(path=persist_dir)
    assert client.list_collections() == []
