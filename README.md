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

KJV and BSB (public domain) and NKJV (default). NKJV is copyrighted by Thomas
Nelson: only curated story passages are used, loaded from a private, git-ignored
file in `backend/data/private/`, with the copyright notice shown wherever it
appears. The public repo and CI use KJV/BSB only.

## Local setup

Prerequisites: Python 3.11+, Node 20+, Docker Desktop.

```bash
cp .env.example .env            # then set DJANGO_SECRET_KEY and POSTGRES_PASSWORD
docker compose up -d db         # PostgreSQL on localhost:5433

cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver     # http://localhost:8000

cd ../frontend
npm install
npm run dev                              # http://localhost:5173
```

Useful URLs: `/api/health/`, `/api/docs/` (Swagger UI), `/admin/`.

## Tests

```bash
backend/.venv/bin/pytest -m "not live"   # in-process tests
backend/.venv/bin/pytest -m live         # needs the API server running
```

Test layout: `tests/api`, `ui`, `db`, `ai_eval`, `prompts`, `regression`, `rag`.

## Project structure

```
backend/    Django project (config/, apps/, services/ai|bible|pdf, data/)
frontend/   React + TypeScript app
tests/      SDET framework, separate from app code
docs/       Project plan, test strategy, eval reports
```
