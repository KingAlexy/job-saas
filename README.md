# Job Search SaaS (`job-saas`)

A Django web application that uses a LangChain tool-calling agent with Google Gemini (`gemini-3.5-flash-lite`) and Bright Data datasets to search job postings from natural-language prompts, processes snapshots asynchronously via Celery and Redis, and stores structured job listings in the database.

## How It Works

1. **Search & Agent Orchestration (`jobs/views.py`, `jobs/services.py`):** Authenticated users submit a job search prompt on `/search`, creating a `pending` `LLMResult` record and invoking `search_jobs_with_agent` with `google_genai:gemini-3.5-flash-lite` and LinkedIn/Glassdoor scraping tools (`search_jobs_on_linkedin`, `search_jobs_on_glassdoor`).
2. **Snapshot Readiness & Background Summarization (`jobs/views.py`, `jobs/tasks.py`):** On `/results`, snapshot readiness is checked via Bright Data's progress endpoint (`is_ready`). Once snapshots are ready, `process_snapshot_and_summarize` runs in a Celery worker to fetch snapshot JSON (`get_data`), extract structured listings using the Pydantic `JobListings` schema (`jobs/llm_schemas.py`), and save `JobListings` records while updating `LLMResult.status` (`pending` -> `processing` -> `ready` or `failed`)[cite: 14].
3. **Authentication & Account Views (`accounts/`):** Supports user signup, login, logout, and a login-protected profile page under `/auth/`[cite: 14].

## Tech Stack

- **Backend & Web:** Python, Django (`accounts`, `core`, `jobs`)[cite: 14]
- **AI & Structured Output:** LangChain (`create_agent`, `init_chat_model`), `google_genai:gemini-3.5-flash-lite`, Pydantic[cite: 14]
- **Job Data & Async Queue:** Bright Data Datasets API, Celery, Redis[cite: 14]
- **Database:** SQLite (`db.sqlite3` via Django ORM)[cite: 14]

## Project Structure

```text
job-saas/
├── accounts/
│   ├── templates/accounts/   # login.html, profile.html, signup.html
│   ├── urls.py
│   └── views.py
├── core/
│   ├── asgi.py
│   ├── celery.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── jobs/
│   ├── templates/jobs/       # results_list.html, search.html
│   ├── llm_schemas.py
│   ├── models.py
│   ├── services.py
│   ├── tasks.py
│   ├── urls.py
│   └── views.py
├── Dockerfile
├── docker.compose.yml
└── manage.py