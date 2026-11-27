# Site Evidence API

Site Evidence API audits the static HTML of a public website and optionally generates a business analysis backed by source excerpts.

This project is derived from [AI-Powered Website Link Analysis API](https://github.com/ChereddyGowtham11/ai-link-analysis). It reuses the original fetcher, SSRF protections, provider adapters, and regression tests. The deterministic page-audit route, typed evidence register, and excerpt-ID verification were added for this version.

## Endpoints

| Endpoint | Purpose | Provider key |
| --- | --- | --- |
| `GET /health` | Process health | None |
| `GET /docs` | Interactive Swagger API explorer | None |
| `POST /page-audit` | Static SEO observations, audit findings, and a numbered register of public source excerpts | None |
| `POST /link-analysis` | Competitors, exactly five search queries, SEO suggestions, services, and target audiences alongside the site audit | Gemini or OpenAI |

Both POST endpoints accept the same JSON body.

```json
{"url":"https://example.com/"}
```

The audit returns sampled pages, their observed titles, descriptions, canonical URLs and heading counts, plus findings supported by the fetched HTML. Evidence IDs are local to one result. Model-verified services carry the ID of a matching affirmative excerpt. The server supplies the corresponding quote and source URL. The model can label other offerings as inferred when the fetched pages provide limited evidence.

The [example analysis](examples/sample_response.json) is a synthetic fixture. The [LLM comparison](docs/LLM_COMPARISON.md) compares provider costs at standard rates.

## Run locally

```bash
python -m venv .venv
```

Activate the environment before installing dependencies. On Windows PowerShell use `.\.venv\Scripts\Activate.ps1`. On macOS or Linux use `source .venv/bin/activate`.

```bash
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 4000
```

Open [Swagger](http://localhost:4000/docs), or run a deterministic page audit.

```bash
curl -fsS http://localhost:4000/page-audit \
  -H 'Content-Type: application/json' \
  -d @examples/sample_request.json
```

To enable `/link-analysis`, copy `.env.example` to the ignored `.env` file and configure `GEMINI_API_KEY` or `OPENAI_API_KEY`. Gemini takes precedence when both are configured. Wikidata discovery is enabled by default, and `COMPETITOR_RESEARCH=off` disables keyless research.

## Deployment

Create a Docker web service from this repository on Render. The included Blueprint selects a free instance and uses `/health` as the health check. The container binds to `0.0.0.0` on Render's supplied `PORT`, with 4000 as its local default.

Once deployed, use the service's assigned URL and append `/docs`. For model analysis, set the new service's own `GEMINI_API_KEY` or `OPENAI_API_KEY` in Render's Environment settings, then redeploy.

## Verification and limits

```bash
python -m pytest -q
python -m ruff check app tests
python -m ruff format --check app tests
```

The application validates public HTTP and HTTPS destinations, rechecks redirects, pins the selected IP address, disables environment proxies, and limits HTML bytes and crawl time. URL query parameters remain available to the website fetch. Citation URLs omit those parameters, and sensitive query values are redacted from the evidence payload.

The audit examines static HTML and sampled headings. It cannot measure rendered accessibility, Core Web Vitals, or search rankings. The shared request budget and concurrency limits apply per process, and counters reset after a restart.
