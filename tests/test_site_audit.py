import httpx

from app.config import get_settings
from app.main import app
from app.schemas import EvidenceItem, SiteAudit
from app.services.site_audit import citation_for_service
from app.services.website_extractor import WebsiteExtractor


async def test_page_audit_runs_without_model_and_redacts_source_urls(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    marker = "SYNTHETIC_PRIVATE_QUERY_VALUE"
    requested = f"https://example.com/?token={marker}"
    seen = []

    async def resolve(_host, _port):
        return ["93.184.216.34"]

    def handler(request):
        seen.append(request.url.params.get("token"))
        return httpx.Response(
            200,
            headers={"Content-Type": "text/html"},
            text=(
                "<html><head><title>Example Studio</title>"
                f'<link rel="canonical" href="https://example.net/?key={marker}">'
                "</head><body><main><h1>Example Studio</h1>"
                "<p>We offer managed network support for small offices.</p>"
                f"<p>Tracking value: {marker}.</p></main></body></html>"
            ),
        )

    try:
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            app.state.website_extractor = WebsiteExtractor(
                get_settings(),
                resolver=resolve,
                transport=httpx.MockTransport(handler),
            )
            result = await client.post("/page-audit", json={"url": requested})
            rejected = await client.post(
                "/page-audit", json={"url": "http://127.0.0.1"}
            )
            needs_key = await client.post(
                "/link-analysis", json={"url": "https://example.com"}
            )
    finally:
        get_settings.cache_clear()

    assert result.status_code == 200
    audit = SiteAudit.model_validate(result.json())
    assert audit.website == "https://example.com/"
    assert {item.code for item in audit.findings} == {
        "missing_meta_description",
        "external_canonical",
    }
    assert audit.evidence[0].id == "p1-e1"
    assert audit.evidence[0].source_url == audit.website
    assert marker not in result.text
    assert seen == [marker]
    assert rejected.status_code == 400
    assert needs_key.status_code == 503


def test_service_citation_requires_a_valid_excerpt_id_and_affirmative_claim():
    offered = EvidenceItem(
        id="p1-e1",
        source_url="https://example.com",
        excerpt="We provide network monitoring for small offices.",
    )
    denied = EvidenceItem(
        id="p1-e2",
        source_url=offered.source_url,
        excerpt="We do not provide data recovery services.",
    )
    index = {item.id: item for item in (offered, denied)}
    assert (
        citation_for_service("network monitoring", offered.id, offered.excerpt, index)
        == offered
    )
    assert (
        citation_for_service("network monitoring", "fake", offered.excerpt, index)
        is None
    )
    assert (
        citation_for_service("data recovery", denied.id, denied.excerpt, index) is None
    )
    assert (
        citation_for_service(
            "network monitoring", offered.id, "fabricated quote", index
        )
        is None
    )
