import re
import shutil
import subprocess
import zipfile
from io import BytesIO

import bibtexparser
import pytest

from app.core.latex_zip import build_export_zip
from app.core.latex_templates import TEMPLATES
from app.schemas.state import Paper, initial_state

_INPUT_RE = re.compile(r"\\input\{([^}]+)\}")
_CITE_KEY_RE = re.compile(r"\\cite\{([^}]+)\}")


def _paper(index: int) -> Paper:
    return Paper(
        title=f"Paper {index}",
        authors=[f"Author {index}"],
        abstract="An abstract.",
        url=f"https://example.com/{index}",
        source="arxiv",
        published="2024-01-01",
    )


def _state(target_journal: str = "IEEE Transactions on Networking"):
    state = initial_state("run-zip", "federated learning", target_journal=target_journal)
    state["papers"] = [_paper(1), _paper(2)]
    state["literature_review"] = "Approach A [1] differs from approach B [2]."
    state["research_gaps"] = "Neither [1] nor [2] addresses non-IID data at scale."
    return state


def _extract(zip_bytes: bytes) -> dict[str, str]:
    with zipfile.ZipFile(BytesIO(zip_bytes)) as zf:
        names = zf.namelist()
        return {
            name: zf.read(name).decode("utf-8")
            for name in names
            if not name.endswith((".cls", ".bst"))
        }


def test_zip_contains_main_tex_sections_bib_and_readme():
    zip_bytes = build_export_zip(_state(), TEMPLATES["ieee"], papers_prompt_limit=8)
    with zipfile.ZipFile(BytesIO(zip_bytes)) as zf:
        names = set(zf.namelist())

    assert "main.tex" in names
    assert "refs.bib" in names
    assert "README.txt" in names
    assert "sections/introduction.tex" in names
    assert "sections/literature_review.tex" in names
    assert "sections/methodology.tex" in names
    assert "sections/results_discussion.tex" in names
    assert "sections/conclusion.tex" in names


def test_zip_bundles_ieee_cls_file():
    zip_bytes = build_export_zip(_state(), TEMPLATES["ieee"], papers_prompt_limit=8)
    with zipfile.ZipFile(BytesIO(zip_bytes)) as zf:
        names = set(zf.namelist())
    assert "IEEEtran.cls" in names


def test_zip_bundles_springer_cls_and_bst_files():
    zip_bytes = build_export_zip(_state(target_journal="Springer LNCS"), TEMPLATES["springer"], papers_prompt_limit=8)
    with zipfile.ZipFile(BytesIO(zip_bytes)) as zf:
        names = set(zf.namelist())
    assert "llncs.cls" in names
    assert "splncs04.bst" in names


def test_zip_generic_template_bundles_no_extra_files():
    zip_bytes = build_export_zip(_state(target_journal=""), TEMPLATES["generic"], papers_prompt_limit=8)
    with zipfile.ZipFile(BytesIO(zip_bytes)) as zf:
        names = set(zf.namelist())
    assert not any(name.endswith((".cls", ".bst")) for name in names)


def test_every_input_path_in_main_tex_exists_in_zip():
    zip_bytes = build_export_zip(_state(), TEMPLATES["elsevier"], papers_prompt_limit=8)
    files = _extract(zip_bytes)

    input_paths = set(_INPUT_RE.findall(files["main.tex"]))
    assert input_paths  # sanity: main.tex actually uses \input
    for path in input_paths:
        assert path in files, f"main.tex \\input{{{path}}} has no matching file in the zip"


def test_no_missing_citation_keys_between_zip_tex_files_and_bib():
    zip_bytes = build_export_zip(_state(), TEMPLATES["ieee"], papers_prompt_limit=8)
    files = _extract(zip_bytes)

    cited_keys: set[str] = set()
    for name, content in files.items():
        if name.endswith(".tex"):
            cited_keys |= set(_CITE_KEY_RE.findall(content))

    library = bibtexparser.loads(files["refs.bib"])
    bib_keys = {entry["ID"] for entry in library.entries}

    assert cited_keys <= bib_keys


def test_readme_lists_todo_sections_and_template_license():
    zip_bytes = build_export_zip(_state(), TEMPLATES["ieee"], papers_prompt_limit=8)
    files = _extract(zip_bytes)
    readme = files["README.txt"]

    assert "methodology.tex" in readme
    assert "results_discussion.tex" in readme
    assert "conclusion.tex" in readme
    assert "LPPL 1.3" in readme


def test_readme_warns_about_out_of_range_citation():
    state = _state()
    state["literature_review"] = "This hallucinates a citation to [99]."
    zip_bytes = build_export_zip(state, TEMPLATES["ieee"], papers_prompt_limit=8)
    files = _extract(zip_bytes)

    assert "[99]" in files["README.txt"]
    assert "Caveat - unresolved citation" in files["README.txt"]


def test_readme_warns_about_missing_gap_analysis():
    state = _state()
    state["research_gaps"] = ""
    zip_bytes = build_export_zip(state, TEMPLATES["ieee"], papers_prompt_limit=8)
    files = _extract(zip_bytes)

    assert "Caveat - no gap analysis" in files["README.txt"]


def test_readme_notes_generic_fallback():
    zip_bytes = build_export_zip(_state(target_journal="an obscure venue"), TEMPLATES["generic"], papers_prompt_limit=8)
    files = _extract(zip_bytes)

    assert "generic, unstyled article class" in files["README.txt"]


@pytest.mark.skipif(
    shutil.which("pdflatex") is None,
    reason="no local LaTeX toolchain available - best-effort compile check only runs if pdflatex is installed",
)
def test_ieee_export_compiles_with_local_pdflatex(tmp_path):
    """Best-effort substitute for 'must compile cleanly on Overleaf': this repo's
    dev environment has no LaTeX toolchain, so this test is a no-op there (skipped,
    not failed) and only actually verifies compilation where pdflatex is present.
    """
    zip_bytes = build_export_zip(_state(), TEMPLATES["ieee"], papers_prompt_limit=8)
    with zipfile.ZipFile(BytesIO(zip_bytes)) as zf:
        zf.extractall(tmp_path)

    result = subprocess.run(
        ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )

    assert (tmp_path / "main.pdf").exists(), result.stdout[-3000:]
