"""Shared prompt-formatting helpers used by multiple agent nodes."""

from app.schemas.state import CriticFeedback, Paper


def format_papers(papers: list[Paper], limit: int = 8) -> str:
    """Numbers each paper [1], [2], ... so the Writer can cite them by that same
    number in-text and in a References section, instead of inventing its own
    numbering (which local models are prone to getting inconsistent).
    """
    if not papers:
        return "(No papers were found by Lit Scout - proceed using general knowledge of the field.)"

    lines = []
    for index, paper in enumerate(papers[:limit], start=1):
        authors = ", ".join(paper["authors"][:3]) or "Unknown authors"
        venue = paper.get("venue") or paper["source"]
        abstract = paper["abstract"][:400] or "(no abstract available)"
        lines.append(
            f"[{index}] **{paper['title']}** ({authors}; {venue}, {paper['published']}) - {paper['url']}\n  {abstract}"
        )
    return "\n".join(lines)


def format_critic_history(history: list[CriticFeedback]) -> str:
    if not history:
        return "(No prior critic feedback yet.)"

    lines = []
    for entry in history:
        verdict = "APPROVED" if entry["approved"] else "CHANGES REQUESTED"
        lines.append(f"- Iteration {entry['iteration']} [{verdict}]: {entry['comments']}")
    return "\n".join(lines)
