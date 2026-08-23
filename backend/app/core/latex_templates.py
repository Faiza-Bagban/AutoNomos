"""LaTeX template selection: maps a free-text target journal to a bundled template.

Only a small, curated set of publisher-name and well-known-journal-name patterns are
matched - this is deliberately not a comprehensive journal database (no free one
exists for this purpose), so an unrecognized target_journal falls back to a plain,
unstyled `article` template rather than guessing wrong.

Bundled templates and their real provenance/licenses are documented in
app/resources/latex_templates/PROVENANCE.md - notably "springer" here is Springer's
own official LNCS package (llncs.cls), substituted for the originally-planned
svjour3 after discovering that package doesn't exist under that name and its real
CTAN equivalent has undocumented ("noinfo") licensing.
"""

from pathlib import Path
from typing import NamedTuple

_TEMPLATES_ROOT = Path(__file__).resolve().parents[1] / "resources" / "latex_templates"


class TemplateInfo(NamedTuple):
    key: str
    display_name: str
    documentclass: str
    documentclass_options: str  # passed as \documentclass[options]{...}; "" for none
    bundled_files: tuple[str, ...]  # filenames under _TEMPLATES_ROOT / key
    bibliography_style: str
    is_fallback: bool = False
    license: str = ""  # "" for templates needing no bundled/attributed file (generic)
    source_url: str = ""


TEMPLATES: dict[str, TemplateInfo] = {
    "ieee": TemplateInfo(
        key="ieee",
        display_name="IEEE (IEEEtran)",
        documentclass="IEEEtran",
        documentclass_options="conference",
        bundled_files=("IEEEtran.cls",),
        bibliography_style="IEEEtran",
        license="LPPL 1.3",
        source_url="https://mirrors.ctan.org/macros/latex/contrib/IEEEtran/IEEEtran.cls",
    ),
    "springer": TemplateInfo(
        key="springer",
        display_name="Springer (LNCS)",
        documentclass="llncs",
        documentclass_options="",
        bundled_files=("llncs.cls", "splncs04.bst"),
        bibliography_style="splncs04",
        license="CC BY 4.0",
        source_url="https://mirrors.ctan.org/macros/latex/contrib/llncs.zip",
    ),
    "elsevier": TemplateInfo(
        key="elsevier",
        display_name="Elsevier (elsarticle)",
        documentclass="elsarticle",
        documentclass_options="preprint,12pt",
        bundled_files=("elsarticle.cls",),
        bibliography_style="elsarticle-num",
        license="LPPL 1.3",
        source_url="https://mirrors.ctan.org/macros/latex/contrib/elsarticle.zip",
    ),
    "generic": TemplateInfo(
        key="generic",
        display_name="Generic (unstyled)",
        documentclass="article",
        documentclass_options="11pt",
        bundled_files=(),
        bibliography_style="plain",
        is_fallback=True,
    ),
}

# Deliberately small and curated - publisher names plus a handful of well-known
# journal name fragments, not an attempt at a comprehensive journal/publisher
# database. First matching key wins.
_PATTERNS: dict[str, tuple[str, ...]] = {
    "ieee": ("ieee",),
    "springer": (
        "springer",
        "lecture notes in computer science",
        " lncs ",
        "nature",  # Springer Nature-published journals
    ),
    "elsevier": (
        "elsevier",
        "pattern recognition",
        "neurocomputing",
        "information sciences",
        "journal of computational physics",
        "expert systems with applications",
        "knowledge-based systems",
    ),
}


def select_template(target_journal: str) -> TemplateInfo:
    normalized = f" {target_journal.strip().lower()} "
    for key, patterns in _PATTERNS.items():
        if any(pattern in normalized for pattern in patterns):
            return TEMPLATES[key]
    return TEMPLATES["generic"]


def template_files_dir(template: TemplateInfo) -> Path:
    return _TEMPLATES_ROOT / template.key
