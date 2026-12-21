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
| AI | Ollama with qwen2.5:7b locally (fake provider in CI); cloud providers later |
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
.venv/bin/python manage.py runserver 8001   # http://localhost:8001

cd ../frontend
npm install
npm run dev                              # http://localhost:5173
```

Useful URLs: `/api/health/`, `/api/docs/` (Swagger UI), `/admin/`.

To use `/admin/` and the staff-only `/api/users/`, create a staff account with
`.venv/bin/python manage.py createsuperuser`.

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
| GET | `/api/bible/stories/` | Well-known children's Bible stories for the story picker (public) |
| GET | `/api/bible/translations/` | KJV/BSB/NKJV, default, fallback, verses loaded (public) |
| GET | `/api/bible/books/`, `/api/bible/books/{number}/` | 66 books; detail adds chapter verse counts (public) |
| GET | `/api/bible/references/check/?reference=` | Validate a reference, get its canonical form (public) |
| GET | `/api/bible/passage/?reference=&translation=` | Scripture text, with BSB fallback (max 200 verses) |
| POST | `/api/stories/generate/` | Generate a story and questions (detail includes the `scripture` block) |
| GET | `/api/stories/`, `/api/stories/{id}/` | List (filter: `age_group`, `translation`, `search`) / detail |
| DELETE | `/api/stories/{id}/` | Delete a story (and its worksheets) |
| POST | `/api/worksheets/generate/` | Generate a worksheet from a story |
| GET, PATCH, DELETE | `/api/worksheets/`, `/api/worksheets/{id}/` | List / edit / delete |
| POST | `/api/worksheets/{id}/pdf/` | Download a printable PDF; `?page_size=letter` (default) or `a4` |
| POST, GET, DELETE | `/api/reading-plans/`, `/api/reading-plans/{id}/` | Generate / list / delete reading plans |
| GET | `/api/ai-requests/`, `/api/ai-requests/{id}/` | Audit trail of AI calls |
| GET | `/api/users/`, `/api/users/{id}/` | **Staff only** (`is_staff`): all users with content counts; filter `role`, `is_active`, `is_staff`, `search`. Others get 403 |

Generate endpoints are rate-limited (`GENERATE_THROTTLE_RATE`, default 60/hour).
If the AI output fails JSON or schema validation, nothing is saved and the API
returns **502** with the `ai_request_id` of the audit record.

## AI generation

`AI_PROVIDER=fake` (the default, used in CI) returns deterministic output, so the
whole API works and is tested without a real model. `AI_PROVIDER=ollama` uses a
local model:

```bash
brew install ollama && ollama pull qwen2.5:7b   # about 4.7 GB
# then in .env: AI_PROVIDER=ollama
```

How a generation works:

1. A versioned prompt is built from `backend/services/ai/prompts/` (for example
   `story_text_v1.txt`, `story_v2.txt`, `worksheet_v1.txt`, `reading_plan_v1.txt`,
   plus `system_v2.txt` and `repair_v2.txt`). It includes the passage text from
   the Bible database, the age group's rules (sentence length, guidance, story
   length) and the output type.
2. Stories take two calls. Step 1 writes the story as plain text, because small
   local models write longer, better prose without a JSON constraint. Step 2
   returns the title, questions, memory verse, activities and lesson plan as
   JSON, with the passage's verses numbered so the memory verse is a real one.
3. For JSON steps, the output schema (pydantic) is sent to Ollama as a JSON
   schema, which constrains the model to schema-shaped JSON.
4. Every reply is parsed, validated and checked: references exist, the memory
   verse is inside the passage, the story is long enough for the age group,
   questions match the output type, and full lessons have activities and a
   lesson plan.
5. If any of that fails, the model gets **one repair attempt** with the problems
   listed. If the repair also fails, the API returns 502 and saves nothing.

Every call is recorded in `/api/ai-requests/` with the prompt version, model,
attempts, each failed attempt's error and output, token counts and latency.

Full lessons (`output_type: full_lesson`) also return `activities` (games,
crafts, drama, songs, prayers) and a timed `lesson_plan`.

## Web app

The React app (`frontend/`, http://localhost:5173) covers the whole journey:

1. **Sign up or log in.** It uses JWT. When the access token expires, the app refreshes it once without interrupting you, and protected pages send you to the login page and back.
2. **New story.** Pick one of the curated children's stories or type any passage; the reference is checked as you type. Then choose an age group, a translation (NKJV by default, with a note when it falls back to BSB) and what to make.
3. **Story page.** The scripture text is shown in its own parchment-style block with its copyright notice, kept apart from the AI-written retelling. Below it are the memory verse, questions (answers hidden until asked), activities and the lesson plan.
4. **Worksheets.** Choose one of the eight types. The editor lets you change the title, instructions and items. It checks the items before saving, and verse-tracing scripture can't be edited. A live PDF preview and download are next to it, in Letter or A4.
5. **Dashboard and lists.** Recent stories and worksheets, search and filters.
6. **Assistant.** A placeholder until Phase 7.

AI calls show a waiting panel that counts the seconds, since a local model can take a minute or more. Errors show the backend's message, and AI failures include the audit record id. Every interactive element has a `data-testid` for Playwright.

```bash
cd frontend
npm run dev        # dev server; /api is proxied to the backend on :8001
npm run typecheck
npm run lint
npm run build
```

## Worksheet PDFs

`backend/services/pdf/` has one ReportLab builder per worksheet type:

| Type | Worksheet page | Answer key |
|---|---|---|
| Fill in the blanks | Word bank, numbered sentences with blanks | Answers in order |
| Match the following | Two columns, right column shuffled so no pair starts matched | Letter for each item |
| Multiple choice | Questions with lettered options | Letter and answer |
| True or false | Statements with True and False boxes | True or False |
| Word search | Letter grid and a word list. Directions depend on age: 3-5 across and down; 6-8 adds diagonals; 9-12 adds backwards | Grid with the words shaded, plus each word's row, column and direction |
| Bible verse tracing | Verse in a shaded scripture block, dotted letters to trace on handwriting guides, then empty lines | None |
| Handwriting practice | Model line, dotted copy, empty guide lines | None |
| Coloring | One page per scene: a drawing frame with outline stars, hearts and flowers, and the caption in hollow letters | None |

- **Age groups.** Younger children get bigger text, bigger tracing letters and bigger grid cells.
- **Answer key.** It goes on its own page and can be turned off with `include_answer_key`.
- **Footer.** Every page has a page number and, for NKJV, the copyright notice.
- **Grids and shuffles.** They are seeded from the worksheet id and its content. The same worksheet always prints the same way, and editing its content gives a fresh layout.
- **Paper size.** Letter is the default. Set `WORKSHEET_PAGE_SIZE` to change it, or pass `?page_size=a4` per download.
- **Fonts.** ReportLab's bundled Bitstream Vera Sans is used. For a child-friendly font, point `WORKSHEET_FONT_REGULAR` and `WORKSHEET_FONT_BOLD` at TTF files, for example SIL's Andika (OFL licence).
- **Text is real PDF text.** This includes the dotted and hollow letters, so the tests in `tests/pdf/` check with pypdf that every item, answer and notice is printed.

## Tests

```bash
backend/.venv/bin/pytest -m "not live"   # API, contract and DB tests (starts its own test server)
backend/.venv/bin/pytest -m live         # smoke tests against the running server on :8001
backend/.venv/bin/pytest -m db           # just the database validation tests
backend/.venv/bin/pytest -m unit         # parser, prompts, schemas, Ollama client, PDFs (no database)
backend/.venv/bin/pytest -m ai_eval      # real model (opt-in): 10 stories, 8 worksheets, a plan
```

- **API tests** (`tests/api/`) send real HTTP requests (pytest + requests) to a
  test server with its own empty database.
- **Contract tests** (`tests/contracts.py`) check every response shape strictly,
  so renamed or unexpected fields fail.
- **DB tests** (`tests/db/`) create data through the API, then check PostgreSQL
  directly with the ORM and raw SQL.
- **AI failure tests** switch to fake providers that return broken JSON,
  schema-violating output, or references to verses that don't exist.
- **Prompt tests** (`tests/prompts/`) render every template and check it carries
  the passage, age rules and schema, and test the Ollama client with mocked HTTP.
- **PDF tests** (`tests/pdf/`) render every worksheet type in memory and use
  pypdf to check content, answer keys, page sizes and the NKJV notice; plus the
  word-search generator (placement, directions per age, determinism).
- **AI evaluation** (`tests/ai_eval/`, excluded by default) runs the real local
  model and writes `reports/ai_eval/<model>.json` with validity, attempts,
  latency, tokens, story length and sentence-length fit.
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
# bible-story-ai
# bible-story-ai
