# AI-Powered Children's Bible Story & Worksheet Generator

Parents and teachers pick a Bible passage and an age group; the app generates a
children's story, questions, quizzes, a memory verse, a lesson plan and printable
worksheets — all based on verified scripture. Built as an SDET portfolio project
with API, UI, database and AI-evaluation test suites running in CI.

See [docs/Project_Plan.docx](docs/Project_Plan.docx) for the full plan.

## Stack

| Layer | Technology |
|---|---|
| Frontend | React + TypeScript (Vite), React Query, React Router |
| Backend | Django + Django REST Framework, JWT auth, drf-spectacular |
| Database | PostgreSQL 17 (Docker) |
| AI | Microsoft Foundry / Hugging Face / Ollama (fake provider in CI) |
| PDF | ReportLab |
| Testing | Pytest, Requests, Playwright, DeepEval, GitHub Actions |

## Bible translations

KJV and BSB (public domain, full text in `backend/data/bibles/`) and NKJV
(default). NKJV is copyrighted by Thomas Nelson: only curated story passages
(max 500 verses) are loaded, from a private, git-ignored file, with the
copyright notice shown wherever it appears. When a passage isn't loaded in
NKJV, the app falls back to BSB and says so. The public repo and CI use KJV and
BSB only. See [backend/data/README.md](backend/data/README.md).

Scripture is never written by the AI. References are parsed and checked
against the real versification (`Daniel 13` and `Jude 2:1` are rejected), verse
text comes only from the database, and any reference the AI returns is
validated before anything is saved.

## Local setup

Prerequisites: Python 3.11+, Node 20+, Docker Desktop.

```bash
cp .env.example .env            # then set DJANGO_SECRET_KEY and POSTGRES_PASSWORD
docker compose up -d db         # PostgreSQL on localhost:5433

cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py load_bible    # loads KJV + BSB (~62,000 verses, a few seconds)
.venv/bin/python manage.py runserver     # http://localhost:8001

cd ../frontend
npm install
npm run dev                              # http://localhost:5173
```

Useful URLs: `/api/health/`, `/api/docs/` (Swagger UI), `/admin/`.

## API

All endpoints except register, login, refresh, health, age groups and the
public Bible endpoints (translations, books, reference check) need a
JWT: `Authorization: Bearer <access token>`. Users only ever see their own data.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register/` | Create a parent or teacher account |
| POST | `/api/auth/login/` | Email + password → access and refresh tokens |
| POST | `/api/auth/refresh/` | New access token |
| GET, PATCH | `/api/auth/me/` | Your profile |
| GET | `/api/age-groups/`, `/api/age-groups/{code}/` | Age groups (public) |
| GET | `/api/bible/translations/` | KJV/BSB/NKJV, default, fallback, verses loaded (public) |
| GET | `/api/bible/books/`, `/api/bible/books/{number}/` | 66 books; detail adds chapter verse counts (public) |
| GET | `/api/bible/references/check/?reference=` | Validate a reference, get its canonical form (public) |
| GET | `/api/bible/passage/?reference=&translation=` | Scripture text, with BSB fallback (max 200 verses) |
| POST | `/api/stories/generate/` | Generate a story and questions (detail includes the `scripture` block) |
| GET | `/api/stories/`, `/api/stories/{id}/` | List (filter: `age_group`, `translation`, `search`) / detail |
| DELETE | `/api/stories/{id}/` | Delete a story (and its worksheets) |
| POST | `/api/worksheets/generate/` | Generate a worksheet from a story |
| GET, PATCH, DELETE | `/api/worksheets/`, `/api/worksheets/{id}/` | List / edit / delete |
| POST | `/api/worksheets/{id}/pdf/` | Download a printable PDF |
| POST, GET, DELETE | `/api/reading-plans/`, `/api/reading-plans/{id}/` | Generate / list / delete reading plans |
| GET | `/api/ai-requests/`, `/api/ai-requests/{id}/` | Audit trail of AI calls |

Generate endpoints are rate-limited (`GENERATE_THROTTLE_RATE`, default 60/hour).
If the AI output fails JSON or schema validation, nothing is saved and the API
returns **502** with the `ai_request_id` of the audit record.

`AI_PROVIDER=fake` (the default) returns deterministic output, so the whole
API works and is tested without a real model. Real providers arrive in Phase 4.

## Tests

```bash
backend/.venv/bin/pytest -m "not live"   # API, contract and DB tests (starts its own test server)
backend/.venv/bin/pytest -m live         # smoke tests against the running server on :8001
backend/.venv/bin/pytest -m db           # just the database validation tests
backend/.venv/bin/pytest -m unit         # reference parser (no database), runs in under a second
```

- **API tests** (`tests/api/`) send real HTTP requests (pytest + requests) to a
  test server with its own empty database.
- **Contract tests** (`tests/contracts.py`) check every response shape strictly,
  so renamed or unexpected fields fail.
- **DB tests** (`tests/db/`) create data through the API, then check PostgreSQL
  directly with the ORM and raw SQL.
- **AI failure tests** switch to fake providers that return broken JSON,
  schema-violating output, or references to verses that don't exist.
- **Reference parser tests** (`tests/bible/`) are a table of 100+ valid and
  invalid references.
- **Bible data tests** (`tests/db/test_bible_data.py`) check verse counts for
  every book and chapter against the versification, and that the loader
  rejects bad files. The test run loads KJV and BSB once and keeps them
  across tests.

Test layout: `tests/api`, `bible`, `ui`, `db`, `ai_eval`, `prompts`, `regression`, `rag`.

## Project structure

```
backend/    Django project (config/, apps/, services/ai|bible|pdf, data/bibles/)
frontend/   React + TypeScript app
tests/      SDET framework, separate from app code
docs/       Project plan, test strategy, eval reports
```
