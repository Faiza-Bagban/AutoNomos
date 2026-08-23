import re

import bibtexparser
import pytest

from app.core.latex_export import generate_bibliography, generate_main_tex
from app.core.latex_templates import TEMPLATES
from app.schemas.state import Paper, initial_state

_CITE_KEY_RE = re.compile(r"\\cite\{([^}]+)\}")


def _paper(index: int, source: str = "arxiv", venue: str = "") -> Paper:
    return Paper(
        title=f"Paper Title {index} & Special % Chars",
        authors=[f"Author {index}", f"Coauthor {index}"],
        abstract="An abstract.",
        url=f"https://example.com/{index}",
        source=source,
        published="2024-01-01" if source == "arxiv" else "2023",
        venue=venue,
        doi=f"10.1000/{index}" if source != "arxiv" else "",
    )


@pytest.fixture
def state_with_papers():
    state = initial_state("run-1", "graph neural networks", target_journal="IEEE Transactions on Neural Networks")
    state["papers"] = [_paper(1), _paper(2, source="crossref", venue="Journal of Testing")]
    state["literature_review"] = (
        "Prior work on GNNs [1] established strong baselines, while [2] extended "
        "this to heterogeneous graphs. Together [1][2] form the basis of this survey."
    )
    state["research_gaps"] = (
        "Despite the progress in [1] and [2], no prior work addresses scalability "
        "under adversarial conditions, which this paper targets."
    )
    return state


def test_generate_bibliography_produces_valid_bibtex(state_with_papers):
    bib_source = generate_bibliography(state_with_papers["papers"], limit=8)

    library = bibtexparser.loads(bib_source)

    assert len(library.entries) == 2
    keys = {entry["ID"] for entry in library.entries}
    assert keys == {"ref1", "ref2"}


def test_generate_bibliography_uses_misc_for_arxiv_and_article_otherwise(state_with_papers):
    bib_source = generate_bibliography(state_with_papers["papers"], limit=8)
    library = bibtexparser.loads(bib_source)

    entries_by_id = {entry["ID"]: entry for entry in library.entries}
    assert entries_by_id["ref1"]["ENTRYTYPE"] == "misc"
    assert entries_by_id["ref2"]["ENTRYTYPE"] == "article"
    assert entries_by_id["ref2"]["journal"] == "Journal of Testing"


def test_generate_bibliography_escapes_special_characters(state_with_papers):
    bib_source = generate_bibliography(state_with_papers["papers"], limit=8)
    assert "&" not in bib_source.replace(r"\&", "")
    assert r"\&" in bib_source


def test_generate_main_tex_converts_citations_to_cite_commands(state_with_papers):
    template = TEMPLATES["ieee"]
    tex = generate_main_tex(state_with_papers, template, papers_prompt_limit=8)

    assert r"\cite{ref1}" in tex
    assert r"\cite{ref2}" in tex
    assert "[1]" not in tex
    assert "[2]" not in tex


def test_generate_main_tex_leaves_out_of_range_citation_as_plain_text():
    state = initial_state("run-2", "topic", target_journal="")
    state["papers"] = [_paper(1)]
    state["literature_review"] = "This cites a real paper [1] and a hallucinated one [7]."
    state["research_gaps"] = ""

    tex = generate_main_tex(state, TEMPLATES["generic"], papers_prompt_limit=8)

    assert r"\cite{ref1}" in tex
    assert r"\cite{ref7}" not in tex
    assert "[7]" in tex  # left untouched rather than emitting a dangling \cite


def test_no_missing_citation_keys_between_tex_and_bib(state_with_papers):
    template = TEMPLATES["springer"]
    tex = generate_main_tex(state_with_papers, template, papers_prompt_limit=8)
    bib_source = generate_bibliography(state_with_papers["papers"], limit=8)
    library = bibtexparser.loads(bib_source)

    bib_keys = {entry["ID"] for entry in library.entries}
    cited_keys = set(_CITE_KEY_RE.findall(tex))

    assert cited_keys <= bib_keys


def test_generate_main_tex_marks_unpopulated_sections_as_todo(state_with_papers):
    tex = generate_main_tex(state_with_papers, TEMPLATES["elsevier"], papers_prompt_limit=8)

    assert "% TODO: write the abstract." in tex
    assert "\\section{Methodology}" in tex
    assert "% TODO: write this section." in tex


def test_generate_main_tex_uses_generic_fallback_note_only_when_unstyled():
    state = initial_state("run-3", "topic")
    state["papers"] = []

    generic_tex = generate_main_tex(state, TEMPLATES["generic"], papers_prompt_limit=8)
    ieee_tex = generate_main_tex(state, TEMPLATES["ieee"], papers_prompt_limit=8)

    assert "no bundled template matched" in generic_tex
    assert "no bundled template matched" not in ieee_tex
