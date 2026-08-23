"""Downloads and extracts text from open-access full-text PDFs (Unpaywall's
full_text_url). Best-effort by design: many publisher-hosted PDFs are behind
anti-bot protection - verified live that dl.acm.org returns a Cloudflare
challenge page (HTTP 403, text/html) instead of the actual PDF for a URL
Unpaywall itself classified as open access - or otherwise fail to download or
parse. Any failure here just means the paper's notes fall back to
abstract-only; never a fatal error for the pipeline.
"""

import io
import logging

import httpx
import pypdf

logger = logging.getLogger(__name__)

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)
_MAX_DOWNLOAD_BYTES = 25 * 1024 * 1024  # 25MB safety cap
_MAX_PAGES = 12  # full papers can run 30+ pages; this is plenty of material for notes


async def fetch_full_text(url: str, max_chars: int, timeout: float) -> str:
    """Returns extracted plain text truncated to max_chars, or "" on any failure
    (network error, non-200, non-PDF content-type, oversized download, unparseable
    PDF) - callers should treat "" as "fall back to abstract-only", not an error.
    """
    if not url:
        return ""

    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            response = await client.get(url, headers={"User-Agent": _USER_AGENT})
    except httpx.RequestError as exc:
        logger.warning("Full-text download failed for %s: %s", url, exc)
        return ""

    if response.status_code != 200:
        logger.warning("Full-text download got status %s for %s", response.status_code, url)
        return ""

    content_type = response.headers.get("content-type", "")
    if "pdf" not in content_type.lower():
        logger.warning("Full-text URL %s did not return a PDF (content-type: %s)", url, content_type)
        return ""

    if len(response.content) > _MAX_DOWNLOAD_BYTES:
        logger.warning("Full-text PDF at %s exceeds the size cap, skipping", url)
        return ""

    try:
        reader = pypdf.PdfReader(io.BytesIO(response.content))
        text_parts: list[str] = []
        total_len = 0
        for page in reader.pages[:_MAX_PAGES]:
            page_text = page.extract_text() or ""
            text_parts.append(page_text)
            total_len += len(page_text)
            if total_len >= max_chars:
                break
    except Exception as exc:  # noqa: BLE001 - pypdf raises various errors on malformed/encrypted PDFs
        logger.warning("Failed to parse PDF at %s: %s", url, exc)
        return ""

    return " ".join(text_parts)[:max_chars].strip()
