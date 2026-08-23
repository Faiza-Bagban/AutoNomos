"""Generates a LaTeX main document and BibTeX bibliography from a completed research
run's state - Slice 3 of the literature-intelligence + journal-export feature.
Template selection is in app/core/latex_templates.py.

Citation numbering matches every other agent's [n] convention (see
app/agents/prompts.py::format_papers) - BibTeX keys are "ref1", "ref2", ... in the
same order as `papers`, so `\\cite{refN}` always corresponds to reference [N]
everywhere else in the pipeline's output.

Populates Introduction (framed from the topic + the Literature Reviewer's gap
analysis, since gaps are naturally the motivation for new work), Literature Review
(the Literature Reviewer's thematic synthesis), and References from real pipeline
output. Deliberately does NOT auto-generate Abstract, Methodology, Results &
Discussion, or Conclusion - those are left as clearly marked TODO placeholders for
the user to write themselves on Overleaf; this is a drafting aid, not a paper-writer.

Known simplification: all four templates share one plain \\title/\\author/\\maketitle
front matter rather than each template's specialized macros (e.g. elsarticle's own
`frontmatter` environment for author/affiliation blocks). This keeps every generated
document compiling out of the box; publisher-specific front-matter polish is left to
the user. Documented here and in backend/README.md rather than silently claimed as
full per-template fidelity.
"""

import re

from app.core.latex_templates import TemplateInfo
from app.schemas.state import Paper, ResearchState

_CITATION_RE = re.compile(r"\[(\d+)\]")

_LATEX_SPECIAL_CHARS = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
_LATEX_ESCAPE_RE = re.compile("|".join(re.escape(c) for c in _LATEX_SPECIAL_CHARS))


def _escape_latex(text: str) -> str:
    return _LATEX_ESCAPE_RE.sub(lambda m: _LATEX_SPECIAL_CHARS[m.group()], text or "")


def _convert_citations(text: str, valid_indices: set[int]) -> str:
    """Converts bracketed numeric citations like '[3]' into '\\cite{ref3}' commands.

    Only converts indices that actually have a bibliography entry (`valid_indices`).
    A local model can occasionally cite a number outside the reviewed paper range;
    rather than emitting a `\\cite{}` that would render as "??" (or fail to compile
    under strict bibliography backends), an out-of-range bracket is left as plain
    text so the document always compiles cleanly. See generate_main_tex's docstring.
    """

    def _replace(match: re.Match[str]) -> str:
        index = int(match.group(1))
        if index in valid_indices:
            return rf"\cite{{ref{index}}}"
        return match.group(0)

    return _CITATION_RE.sub(_replace, text or "")


def _prepare_prose(text: str, valid_indices: set[int]) -> str:
    """Escapes LaTeX special characters, then converts [n] citations.

    Order matters: none of the escaped characters (\\ & % $ # _ { } ~ ^) include the
    square brackets the citation regex looks for, so escaping first is always safe
    and citation conversion still matches correctly on the escaped text afterward.
    """
    return _convert_citations(_escape_latex(text), valid_indices)


def _bibtex_authors(authors: list[str]) -> str:
    return " and ".join(authors) if authors else "Unknown Author"


def _bibtex_year(published: str) -> str:
    # Every date format we see (plain "YYYY", "YYYY-MM", full ISO datetime) starts
    # with the 4-digit year, so the first 4 digits found are always the year.
    digits = "".join(ch for ch in (published or "") if ch.isdigit())
    return digits[:4] if len(digits) >= 4 else "n.d."


def generate_bibliography(papers: list[Paper], limit: int) -> str:
    """Produces a .bib file body: one entry per paper (up to `limit`, matching the
    same [n] numbering used throughout the rest of the pipeline's prose). arXiv
    preprints use @misc (the conventional BibTeX type for preprints); everything
    else uses @article with the paper's venue as the journal field - a pragmatic
    simplification (including for conference papers) that prioritizes always-valid
    BibTeX over perfectly precise entry-type classification.
    """
    entries = []
    for index, paper in enumerate(papers[:limit], start=1):
        key = f"ref{index}"
        title = _escape_latex(paper["title"])
        authors = _escape_latex(_bibtex_authors(paper["authors"]))
        year = _bibtex_year(paper.get("published", ""))
        url = paper.get("url", "")

        if paper.get("source") == "arxiv":
            entries.append(
                f"@misc{{{key},\n"
                f"  author = {{{authors}}},\n"
                f"  title = {{{{{title}}}}},\n"
                f"  year = {{{year}}},\n"
                f"  eprint = {{{paper.get('doi', '') or url}}},\n"
                f"  note = {{arXiv preprint}}\n"
                f"}}"
            )
        else:
            venue = _escape_latex(paper.get("venue") or paper.get("source", ""))
            entries.append(
                f"@article{{{key},\n"
                f"  author = {{{authors}}},\n"
                f"  title = {{{{{title}}}}},\n"
                f"  journal = {{{venue}}},\n"
                f"  year = {{{year}}},\n"
                f"  url = {{{url}}}\n"
                f"}}"
            )
    return "\n\n".join(entries) + "\n" if entries else ""


_METHODOLOGY_TODO = "% TODO: write this section.\n"
_RESULTS_DISCUSSION_TODO = "% TODO: write this section.\n"
_CONCLUSION_TODO = "% TODO: write this section.\n"

# Section name -> (zip filename, title). Shared by generate_main_tex (inline) and
# generate_section_files/generate_main_tex_shell (split-file, for the Slice 4 zip
# bundle) so both stay in sync with the same section list and ordering.
_SECTIONS = (
    ("introduction", "sections/introduction.tex", "Introduction"),
    ("literature_review", "sections/literature_review.tex", "Literature Review"),
    ("methodology", "sections/methodology.tex", "Methodology"),
    ("results_discussion", "sections/results_discussion.tex", "Results and Discussion"),
    ("conclusion", "sections/conclusion.tex", "Conclusion"),
)


def _valid_citation_indices(state: ResearchState, papers_prompt_limit: int) -> set[int]:
    return set(range(1, min(len(state["papers"]), papers_prompt_limit) + 1))


def _render_sections(state: ResearchState, valid_indices: set[int]) -> dict[str, str]:
    """Renders each section's body (no `\\section{}` wrapper - that's added by
    whichever caller assembles the final document, inline or via `\\input`).
    """
    topic = _escape_latex(state["topic"])
    target_journal = _escape_latex(state.get("target_journal") or "")
    literature_review = _prepare_prose(state.get("literature_review", ""), valid_indices)
    research_gaps = _prepare_prose(state.get("research_gaps", ""), valid_indices)

    intro_body = f"This paper investigates {topic}."
    if target_journal:
        intro_body += f" Prepared with {target_journal} in mind."
    intro_body += "\n\n" + (
        research_gaps
        or "% TODO: no gap analysis was available to seed this section further."
    )

    lit_review_body = literature_review or "% TODO: no literature review was available to populate this section."

    return {
        "introduction": intro_body,
        "literature_review": lit_review_body,
        "methodology": _METHODOLOGY_TODO.strip(),
        "results_discussion": _RESULTS_DISCUSSION_TODO.strip(),
        "conclusion": _CONCLUSION_TODO.strip(),
    }


def _class_line(template: TemplateInfo) -> str:
    if template.documentclass_options:
        return f"\\documentclass[{template.documentclass_options}]{{{template.documentclass}}}"
    return f"\\documentclass{{{template.documentclass}}}"


def _fallback_note(template: TemplateInfo) -> str:
    if not template.is_fallback:
        return ""
    return (
        "% NOTE: no bundled template matched your target journal/venue, so this uses\n"
        "% a generic, unstyled article class. Pass a recognized publisher/venue name\n"
        "% (e.g. containing \"IEEE\", \"Springer\", \"Elsevier\") for a styled template.\n"
    )


def generate_main_tex(state: ResearchState, template: TemplateInfo, papers_prompt_limit: int) -> str:
    """Builds a single, self-contained main.tex body with all section content
    inline. `papers_prompt_limit` must match the limit used by
    generate_bibliography for the same run, so [n] citations line up with ref{n}
    bibliography keys.

    For the split-file zip bundle (main.tex + sections/*.tex, used by the
    GET /api/research/{run_id}/export endpoint), see generate_main_tex_shell and
    generate_section_files instead - they render the same content, just split
    across files with \\input instead of inline.
    """
    valid_indices = _valid_citation_indices(state, papers_prompt_limit)
    topic = _escape_latex(state["topic"])
    sections = _render_sections(state, valid_indices)

    return f"""{_fallback_note(template)}{_class_line(template)}
\\usepackage[utf8]{{inputenc}}
\\usepackage{{cite}}

\\title{{{topic}}}
\\author{{% TODO: add author(s)}}

\\begin{{document}}
\\maketitle

\\begin{{abstract}}
% TODO: write the abstract.
\\end{{abstract}}

\\section{{Introduction}}
{sections["introduction"]}

\\section{{Literature Review}}
{sections["literature_review"]}

\\section{{Methodology}}
{sections["methodology"]}

\\section{{Results and Discussion}}
{sections["results_discussion"]}

\\section{{Conclusion}}
{sections["conclusion"]}

\\bibliographystyle{{{template.bibliography_style}}}
\\bibliography{{refs}}

\\end{{document}}
"""


def generate_section_files(state: ResearchState, papers_prompt_limit: int) -> dict[str, str]:
    """Renders each section's body as its own file, keyed by the path it should
    occupy inside the zip bundle (e.g. "sections/introduction.tex"). Pairs with
    generate_main_tex_shell, which \\input{}s each of these paths.
    """
    valid_indices = _valid_citation_indices(state, papers_prompt_limit)
    bodies = _render_sections(state, valid_indices)
    return {path: bodies[name] + "\n" for name, path, _title in _SECTIONS}


def generate_main_tex_shell(state: ResearchState, template: TemplateInfo) -> str:
    """Builds main.tex for the split-file zip bundle: same front matter as
    generate_main_tex, but each section's body lives in its own file (see
    generate_section_files) and is pulled in via \\input instead of inlined.
    """
    topic = _escape_latex(state["topic"])
    input_lines = "\n\n".join(
        f"\\section{{{title}}}\n\\input{{{path}}}" for _name, path, title in _SECTIONS
    )

    return f"""{_fallback_note(template)}{_class_line(template)}
\\usepackage[utf8]{{inputenc}}
\\usepackage{{cite}}

\\title{{{topic}}}
\\author{{% TODO: add author(s)}}

\\begin{{document}}
\\maketitle

\\begin{{abstract}}
% TODO: write the abstract.
\\end{{abstract}}

{input_lines}

\\bibliographystyle{{{template.bibliography_style}}}
\\bibliography{{refs}}

\\end{{document}}
"""
