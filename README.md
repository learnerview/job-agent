# JobAgent

A deployable, local-first career command center. Ingest a resume once, discover and rank live tech internships, prepare grounded application packets, manage public outreach, and turn your evidence into interview readiness. The browser UI is approval-first: it prepares and drafts, but never submits an application or sends an email without an explicit action.

## Product surface

- **Overview** — live job, application, outreach, contact and company counts; source mix; high-signal matches; risk queues and AI status.
- **Jobs** — search, source, work-mode, fit and stipend filters; one-click public-feed sync; guided API/ATS/crawler discovery; five-dimension fit breakdown with evidence confidence; posting-health and stale/ghost-risk signals; job detail; application preparation; interview brief.
- **Applications** — Kanban-style status tracker (`ready`, `applied`, `interview`, `offer`, `rejected`, `archived`), packet download and cover-letter review.
- **Outreach** — draft and prospect creation, public-contact risk checks, message preview, dry-run and explicit real-send confirmation. A company send registry prevents re-contacting the same company.
- **Companies** — searchable registry, ATS/source visibility, contact intelligence with domain and role-inbox risk flags, and public contact discovery.
- **AI Studio** — retrieval-first resume Q&A plus a grounded interview brief with likely questions, STAR stories, gaps, questions to ask and a seven-day plan.
- **Profile** — resume upload, editable profile JSON, candidate snapshot, SMTP/AI runtime status and the application-form demo.

## Fit and posting intelligence

Each job gets a transparent **1–5 fit score**, not a raw keyword percentage. The five weighted dimensions are:

- **Skill requirements** — required vs preferred skills, weighted by title/tag/strong-context signals.
- **Profile evidence** — whether saved projects or achievements demonstrate the covered skills.
- **Role alignment** — direct SDE/software internship, adjacent technical internship, or outside scope. Saved `target_roles` / `avoid_roles` preferences downrank or exclude mismatches; a frontend role cannot be an `Apply` for a backend-focused profile.
- **Stipend quality** — explicit stipend first, company estimate second, unknown last.
- **Posting freshness** — age of the posting date.

The API also returns per-dimension confidence, an overall confidence, `Apply` / `Consider` / `Research first` / `Skip`, evidence status (`demonstrated`, `listed`, `missing`), strengths, gaps, and unknowns. Non-internship roles are capped for the SDE-internship scope.

Job health is tracked separately from fit. Jobs now retain `first_seen_at`, `last_seen_at`, `status` and `repost_count`; upserts preserve the original first-seen timestamp. The risk model flags old listings, jobs not observed recently, thin descriptions, missing stipends, repeated reposts, evergreen/talent-pool language and a few other signals. These are **signals, not accusations**; the UI labels them as verification prompts.

## End-to-end flow

1. **One-time intake** — upload a resume; PDF (`pypdf`), DOCX (`python-docx`), TXT/TEX, or image (Groq vision when configured, local Tesseract otherwise).
2. **Editable profile** — extracted facts are saved in SQLite and editable in the UI; every later step reuses the same profile.
3. **RAG** — LangChain splits the resume, a deterministic NumPy embedding index retrieves evidence offline, and optional `ChatGroq` answers when enabled.
4. **Public research** — allowlisted Wikipedia summary for the company, added to the retrieval context.
5. **Discovery + fit** — public APIs, seeded/discovered India companies, imported ATS boards (Greenhouse/Lever/Ashby/Workable/SmartRecruiters/Recruitee), and an allowlisted same-host careers crawler. Fit is a five-dimension rubric with evidence and confidence; posting health flags stale or thin listings.
6. **Tailoring** — grounded resume summary, cover letter, company research and a tailored `.tex` resume.
7. **Autofill** — parses application form HTML and maps fields to profile values, with a JSON export; uploads and legal answers remain manual.
8. **Recovery** — every packet is written to `artifacts/packets/` and logged in SQLite.
9. **Outreach** — drafts company-specific emails, attaches the resume PDF, applies stipend/contact rules, and sends only after explicit confirmation. Dry-run is the default.
10. **Interview prep** — `jobagent/genai.py` builds a role-specific brief from validated profile evidence and job text. It falls back to a deterministic grounded brief when Groq is off or the response is invalid.

## Run locally

```powershell
pip install -r requirements.txt
python -m uvicorn jobagent.api:app --reload
```

Open `http://127.0.0.1:8000` for the command center. The static UI is served from `jobagent/static/`.

### Private local data

Personal data is kept out of git. The entire `profile/` directory is ignored by `.gitignore` and `.dockerignore`, and no profile file is needed to run the app. A fresh clone uses a generic sample profile until you provide your own data through the Profile tab (resume upload / JSON editor) or by creating files under `profile/`.

Local-only files used when present include `profile/profile.json`, `profile/outreach_contacts.json`, `profile/outreach_targets.json`, `profile/company_registry.json` and `profile/stipend_benchmarks.json`. Never commit them. Back up the folder separately if you want a portable copy of your private working state.

Optional LLM path:

```powershell
$env:GROQ_API_KEY="your_key"
$env:JOBAGENT_USE_GROQ="true"
```

Only when both are set do RAG answers, tailoring, image OCR and interview briefs use Groq/LangChain. The deterministic path works fully offline for PDF/DOCX/TXT and grounded interview prep.

## CLI

```powershell
python -m jobagent.cli refresh
python -m jobagent.cli jobs --role ai
python -m jobagent.cli prepare --job-key RemoteOK_123

python -m jobagent.cli outreach-prospect --min-stipend 25000
python -m jobagent.cli outreach-draft --from-jobs --role sde --location India
python -m jobagent.cli outreach-list
python -m jobagent.cli outreach-show --id 1
python -m jobagent.cli outreach-send --id 1
python -m jobagent.cli outreach-send --id 1 --send

python -m jobagent.cli registry-import
python -m jobagent.cli ats-import --path artifacts/ats_boards.csv
python -m jobagent.cli ats-harvest --limit 100
python -m jobagent.cli companies --city Surat
python -m jobagent.cli registry-crawl --city Surat --limit 25
python -m jobagent.cli registry-discover --seed-url "https://public-directory.example/companies"
python -m jobagent.cli discover --cities "Bengaluru,Hyderabad,Pune,Mumbai,Chennai" --dry-run
python -m jobagent.cli company-sends
```

`ats-import` enriches registry companies from an ATS board CSV; `ats-harvest` fetches those boards and saves only in-scope tech internships. The optional CSV is git-ignored, so both commands accept an explicit `--path`. `discover` also saves only in-scope tech internships by default.

Outreach defaults to a **tech/SDE internship in India**, with remote roles outside India allowed. Non-tech roles are excluded. Drafts require at least **INR 25,000/month**, using explicit salary data or the company benchmark. `outreach-send` is a dry-run unless `--send` is passed. A company send registry prevents duplicate company contact.

## API highlights

- `GET /dashboard` — command-center aggregate.
- `GET /jobs` — filters: `role`, `skills`, `min_score`, `q`, `source`, `remote`, `min_stipend`, `limit`, `offset`. Each result includes `fit` (rubric, evidence, confidence, recommendation) and `job.risk` (liveness, signals).
- `GET /jobs/detail?key=...` — job, full fit rubric, posting-health signals, stipend benchmark, packet and outreach history.
- `GET/PATCH /applications` — packet list and pipeline status updates.
- `GET /contacts` — public contacts with `risk.level` and reasons.
- `GET /companies` — registry search across name, website and notes.
- `GET /outreach` — entries with per-message contact risk.
- `POST /outreach/prospect`, `POST /outreach/draft`, `POST /outreach/send` — create and control outreach.
- `GET /ai/status`, `POST /ai/interview` — grounded interview brief; optional Groq, deterministic fallback.
- `POST /intake`, `GET/PUT /profile`, `POST /ask`, `POST /prepare` — resume-to-packet flow.

## Email / SMTP

Create `job-agent/.env` (git-ignored) with:

```powershell
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_account@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM=your_account@gmail.com
SMTP_FROM_NAME=Your Name
SMTP_TLS=true
SMTP_SSL=false
```

`EMAIL_USER` and `EMAIL_PASSWORD` are accepted as aliases. A Gmail address defaults to `smtp.gmail.com:587`; use an App Password, not the normal account password. General public inboxes may not reach recruiting; the UI flags role-inbox and domain-risk cases. Real sends require a confirmation checkbox and are never triggered by page load.

## Docker

```powershell
docker build -t jobagent .
docker run --rm -p 8000:8000 -e GROQ_API_KEY= -v "${PWD}/profile:/app/profile" jobagent
```

The image never contains profile data. Mount `profile/` only if you want the container to use your local private data.

## Verification

- **72 tests pass** locally and from a clean copy containing only git-tracked files, with no `profile/` directory, using `python -m pytest -q` (one Starlette/httpx deprecation warning).
- Tests cover scoring, deterministic freshness, profile normalization/fallback, fit evidence, source-replaced hybrid RAG with grounded fallback, intake/prepare, applications, outreach draft/send guardrails, contact risk, registry import restrictions, URL safety, API validation and security headers.
- The FastAPI TestClient flow prepares a packet end to end; the UI uses escaped rendering and `http`/`https`-only URLs.
- `profile/` is absent from the tracked tree; tests use generic sample data.

## Boundaries

- Public APIs and Wikipedia are allowlisted and SSRF-checked; private/reserved IPs are blocked and responses are size-capped.
- The careers crawler is same-host, page-limited, delay-limited and respects `robots.txt`; it does not bypass logins or anti-bot controls.
- No credentialed scraping, no LinkedIn/Indeed automation and no auto-submit. The final submit click is always yours.
- Outreach is limited to tech/SDE internships; remote roles are allowed. Public addresses only; the app does not guess addresses.
- Email credentials live in git-ignored `.env`, never in SQLite or the repository.
- Generated LaTeX needs `pdflatex`/`xelatex` to produce a PDF; packets are recoverable text.
- Fit and posting-risk scores are decision aids, not guarantees. Verify the live posting, stipend and company details before applying.
