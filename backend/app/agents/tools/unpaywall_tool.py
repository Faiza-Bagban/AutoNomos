"""Unpaywall per-paper full-text enrichment.

Free, but requires a real identifying email (not an API key) per Unpaywall's terms -
verified live that it rejects generic/example addresses with a 422, so this is a
no-op unless UNPAYWALL_EMAIL is actually configured to a real address.

For each paper with a DOI, checks whether a legal open-access full-text copy exists
and records its URL if so. Runs with bounded concurrency so a large paper list
doesn't hammer the API; any single paper's lookup failing just leaves that paper
unenriched rather than failing the whole pass.

https://unpaywall.org/products/api
"""

import asyncio
import logging

import httpx

from app.schemas.state import Paper

logger = logging.getLogger(__name__)

_MAX_CONCURRENT_LOOKUPS = 5


async def _lookup_one(client: httpx.AsyncClient, base_url: str, email: str, paper: Paper) -> Paper:
    doi = paper.get("doi")
    if not doi:
        return paper

    try:
        response = await client.get(f"{base_url}/{doi}", params={"email": email})
    except httpx.RequestError as exc:
        logger.warning("Unpaywall lookup failed for DOI %s: %s", doi, exc)
        return paper

    if response.status_code != 200:
        logger.warning("Unpaywall returned status %s for DOI %s", response.status_code, doi)
        return paper

    try:
        payload = response.json()
    except ValueError:
        logger.warning("Unpaywall returned malformed JSON for DOI %s", doi)
        return paper

    enriched = Paper(**paper)
    best_location = payload.get("best_oa_location") or {}
    pdf_url = best_location.get("url_for_pdf") or best_location.get("url")
    if payload.get("is_oa") and pdf_url:
        enriched["full_text_url"] = pdf_url
        enriched["full_text_status"] = "available"
    else:
        enriched["full_text_status"] = "unavailable"
    return enriched


async def enrich_with_unpaywall(papers: list[Paper], base_url: str, email: str) -> list[Paper]:
    if not email:
        return papers

    semaphore = asyncio.Semaphore(_MAX_CONCURRENT_LOOKUPS)

    async def _bounded(client: httpx.AsyncClient, paper: Paper) -> Paper:
        async with semaphore:
            return await _lookup_one(client, base_url, email, paper)

    async with httpx.AsyncClient(timeout=10.0) as client:
        return list(await asyncio.gather(*(_bounded(client, paper) for paper in papers)))
