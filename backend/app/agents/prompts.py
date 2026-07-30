"""Shared prompt-formatting helpers used by multiple agent nodes."""

from app.schemas.state import CriticFeedback, Paper


def format_papers(papers: list[Paper], limit: int = 8) -> str:
    if not papers:
        return "(No papers were found by Lit Scout - proceed using general knowledge of the field.)"

    lines = []
    for paper in papers[:limit]:
        authors = ", ".join(paper["authors"][:3]) or "Unknown authors"
        abstract = paper["abstract"][:400]
        lines.append(f"- **{paper['title']}** ({authors}, {paper['source']}, {paper['published']})\n  {abstract}")
    return "\n".join(lines)


def format_critic_history(history: list[CriticFeedback]) -> str:
    if not history:
        return "(No prior critic feedback yet.)"

    lines = []
    for entry in history:
        verdict = "APPROVED" if entry["approved"] else "CHANGES REQUESTED"
        lines.append(f"- Iteration {entry['iteration']} [{verdict}]: {entry['comments']}")
    return "\n".join(lines)
