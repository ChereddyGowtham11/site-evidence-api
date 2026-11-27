from collections import Counter
from urllib.parse import urlsplit

import httpx

from app.schemas import AuditFinding, AuditPage, EvidenceItem, SiteAudit
from app.services.evidence import (
    CLAUSE_BREAK,
    OFFER,
    affirmatively_offered,
    citation_url,
    query_redactor,
    sanitize_evidence,
)
from app.services.website_extractor import Website, clean

MAX_EXCERPTS_PER_PAGE = 6
MAX_EXCERPT_CHARS = 300


def build_site_audit(website: Website, submitted_url: httpx.URL) -> SiteAudit:
    redactor = query_redactor(
        [str(submitted_url), *(page.url for page in website.pages)]
    )
    pages = []
    findings = []
    evidence = []

    for index, page in enumerate(website.pages, 1):
        address = citation_url(page.url, redactor)
        data = sanitize_evidence(page.data, redactor)
        titles = Counter(heading["level"] for heading in data.get("headings", []))
        title = data.get("title") or None
        description = data.get("meta_description") or None
        canonical = data.get("canonical_url") or None
        text = clean(data.get("text"))
        pages.append(
            AuditPage(
                url=address,
                title=title,
                meta_description=description,
                canonical_url=canonical,
                headings=dict(titles),
                sampled_words=len(text.split()),
            )
        )
        for missing, code, message in (
            (not title, "missing_title", "The fetched HTML has no title."),
            (
                not description,
                "missing_meta_description",
                "The fetched HTML has no meta description.",
            ),
            (not titles["h1"], "missing_h1", "No H1 appeared in the sampled headings."),
            (
                titles["h1"] > 1,
                "multiple_h1",
                "Multiple H1 headings appeared in the sample.",
            ),
            (
                bool(
                    canonical and urlsplit(canonical).netloc != urlsplit(address).netloc
                ),
                "external_canonical",
                "The canonical link points to a different host. Check its destination.",
            ),
        ):
            if missing:
                findings.append(AuditFinding(url=address, code=code, message=message))

        candidates = [
            part
            for part in dict.fromkeys(CLAUSE_BREAK.split(text))
            if 24 <= len(part) <= MAX_EXCERPT_CHARS
        ]
        candidates.sort(key=lambda part: OFFER.search(part) is None)
        for position, excerpt in enumerate(candidates[:MAX_EXCERPTS_PER_PAGE], 1):
            evidence.append(
                EvidenceItem(
                    id=f"p{index}-e{position}",
                    source_url=address,
                    excerpt=excerpt,
                )
            )

    return SiteAudit(
        website=pages[0].url,
        pages=pages,
        findings=findings,
        evidence=evidence,
        limitations=website.limitations,
    )


def citation_for_service(
    service_name: str,
    reference: str | None,
    quote: str | None,
    indexed: dict[str, EvidenceItem],
) -> EvidenceItem | None:
    item = indexed.get(reference or "")
    if (
        item
        and quote
        and affirmatively_offered(item.excerpt, service_name, clean(quote))
    ):
        return item
    return None
