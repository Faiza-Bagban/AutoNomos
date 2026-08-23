"""Assembles the self-contained LaTeX export ZIP for a research run - Slice 4 of
the literature-intelligence + journal-export feature.

Bundles main.tex (an \\input-based shell), one .tex file per section, refs.bib,
the selected template's own .cls/.bst files (copied straight from
app/resources/latex_templates/, unmodified - see PROVENANCE.md for their
licenses and sourcing caveats), and a generated README.txt spelling out what's
filled in, what's still a TODO, and any per-run caveats (e.g. a citation the
model hallucinated outside the reviewed paper range, left as plain text rather
than a broken \\cite{}).

No compilation happens here, or anywhere in this project - there's no LaTeX
toolchain in this environment to run one. "Compiles cleanly on Overleaf" is
instead approached via structural correctness (every \\input path present, every
\\cite{} key present in refs.bib, the documentclass's .cls file bundled) plus an
opt-in, skip-if-missing local pdflatex smoke test in tests/test_latex_zip.py.
"""

import io
import re
import zipfile

from app.core.latex_export import generate_bibliography, generate_main_tex_shell, generate_section_files
from app.core.latex_templates import TemplateInfo, template_files_dir
from app.schemas.state import ResearchState

_BRACKETED_CITATION_RE = re.compile(r"\[(\d+)\]")


def _leftover_citation_numbers(text: str) -> set[int]:
    """Numbers still in bracket form after citation conversion - i.e. ones the
    model cited that fell outside the reviewed paper range, deliberately left
    untouched by generate_section_files rather than becoming a dangling
    \\cite{}. Used only to surface an honest warning in README.txt.
    """
    return {int(m) for m in _BRACKETED_CITATION_RE.findall(text)}


def _build_readme(state: ResearchState, template: TemplateInfo, section_files: dict[str, str]) -> str:
    lines = [
        "AutoNomos LaTeX export",
        "======================",
        "",
        f"Topic: {state['topic']}",
        f"Template: {template.display_name} (\\documentclass{{{template.documentclass}}})",
    ]
    if template.license:
        lines.append(f"Template license: {template.license} (source: {template.source_url})")
    if template.is_fallback:
        lines.append(
            "No bundled template matched your target journal/venue, so this used a "
            "generic, unstyled article class. Re-run with a recognized publisher/venue "
            "name (containing \"IEEE\", \"Springer\", or \"Elsevier\") for a styled template."
        )
    lines += [
        "",
        "Filled in from your research run:",
        "  - sections/introduction.tex      framed from your topic + the Literature",
        "                                    Reviewer's gap analysis",
        "  - sections/literature_review.tex the Literature Reviewer's synthesis, with",
        "                                    [n] citations converted to \\cite{refn}",
        "  - refs.bib                       one entry per reviewed paper",
        "",
        "Left for you to write (marked '% TODO:' in each file):",
        "  - the abstract (in main.tex)",
        "  - sections/methodology.tex",
        "  - sections/results_discussion.tex",
        "  - sections/conclusion.tex",
        "",
        "This is a structured drafting aid, not a paper generator - those sections",
        "depend on research results only you have.",
    ]

    leftover: set[int] = set()
    for content in section_files.values():
        leftover |= _leftover_citation_numbers(content)
    if leftover:
        numbers = ", ".join(f"[{n}]" for n in sorted(leftover))
        lines += [
            "",
            "Caveat - unresolved citation(s):",
            f"  The generated text references {numbers}, which doesn't correspond to any",
            "  of the papers reviewed this run. Left as plain bracketed text rather than",
            "  a broken \\cite{} command - a known limitation of citing from a local LLM's",
            "  free-text output. Check these manually before submitting.",
        ]

    if not state.get("research_gaps"):
        lines += [
            "",
            "Caveat - no gap analysis:",
            "  The Literature Reviewer didn't return a research-gaps section for this run",
            "  (more common on smaller local models). The Introduction only has your topic",
            "  to go on - you'll likely want to rewrite it.",
        ]

    lines.append("")
    return "\n".join(lines)


def build_export_zip(state: ResearchState, template: TemplateInfo, papers_prompt_limit: int) -> bytes:
    """Builds the full export .zip as bytes: main.tex, sections/*.tex, refs.bib,
    the template's own bundled .cls/.bst files (if any), and README.txt.
    """
    section_files = generate_section_files(state, papers_prompt_limit)
    main_tex = generate_main_tex_shell(state, template)
    bibliography = generate_bibliography(state["papers"], limit=papers_prompt_limit)
    readme = _build_readme(state, template, section_files)

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("main.tex", main_tex)
        zf.writestr("refs.bib", bibliography)
        zf.writestr("README.txt", readme)
        for path, content in section_files.items():
            zf.writestr(path, content)

        template_dir = template_files_dir(template)
        for filename in template.bundled_files:
            zf.write(template_dir / filename, arcname=filename)

    return buffer.getvalue()
