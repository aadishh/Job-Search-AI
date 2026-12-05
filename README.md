# CareerPilot AI — AI-Powered Job Search & Application Agent

A production-ready full-stack AI Job Search & Application Agent built with **Next.js (App Router, TypeScript, Tailwind CSS)**, **FastAPI**, **PostgreSQL + pgvector**, **Redis + Celery**, and **Google Gemini API (`google-genai` SDK)**.

---

## Architecture Overview

```text
Job-Search-AI/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI entrypoint, CORS, SlowAPI rate limiting, routers
│   │   ├── core/                # Pydantic settings, JWT/bcrypt security, structured JSON logging
│   │   ├── database/            # Async SQLAlchemy, cross-DB pgvector types, Alembic migrations
│   │   ├── models/              # 17 normalized PostgreSQL tables
│   │   ├── schemas/             # Request/response + strict Gemini JSON output schemas
│   │   ├── api/                 # JWT dependencies & modular REST routers
│   │   ├── services/            # Gemini service, resume parser/customizer, matching, cover letters, exports
│   │   ├── agents/              # Discovery, JD analysis, matching, resume tailoring, application prep
│   │   ├── integrations/        # Remotive, Arbeitnow, Greenhouse, Lever, and permitted RSS adapters
│   │   └── tasks/               # Idempotent Celery workers & Beat schedule
│   ├── alembic.ini
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── app/                     # Next.js App Router (all 13 dashboard pages)
│   ├── components/              # Responsive DashboardShell & shadcn/ui-style components
│   ├── hooks/                   # AuthProvider & useAuth
│   ├── services/                # Typed API client communicating with FastAPI
│   ├── types/                   # TypeScript interfaces
│   └── Dockerfile
├── infra/
│   ├── docker-compose.yml       # PostgreSQL (pgvector), Redis, Backend, Celery Worker & Beat, Frontend
│   └── postgres/init.sql        # Enables pgvector & uuid-ossp
└── .env.example
```

---

## Safety & Reliability Guarantees

- **Centralized Gemini Service (`backend/app/services/gemini_service.py`)**: Uses the official `google-genai` SDK, reads `GEMINI_API_KEY` and `GEMINI_MODEL` from environment variables, validates all structured responses with Pydantic, implements exponential backoff retries, timeouts, TTL caching, token tracking (`agent_runs`), and log secret redaction.
- **Prompt-Injection Isolation**: Untrusted job descriptions and resume texts are wrapped in `<UNTRUSTED_*_DATA>` tags with strict system-prompt instructions to ignore embedded commands.
- **No Fabricated Credentials**: Resume parsing, customization, and cover letter generation are strictly grounded in the user's verified profile and uploaded resume; hallucinated employer names are rejected.
- **Hybrid Matching Engine**: Combines deterministic scoring (technical skills, years of experience, education, location, remote compatibility) with `pgvector` embeddings and Gemini semantic alignment.
- **Human-in-the-Loop Application Gate**: Prepares verified profile answers, tailored resumes, and cover letters for preview (`awaiting_approval` / `manual_required`), and never finalizes or submits without explicit user approval (`approved=true` and `confirm_submission=true`).
- **User Data Isolation**: Every user-owned record is scoped to `user_id` via JWT authentication dependencies.

---

## Quick Start (Aiven PostgreSQL + Aiven Valkey + Docker Compose)

1. In the **Aiven Console** (`aiven.io`), create two free-tier services:
   - **Aiven for PostgreSQL** (enable `pgvector`: the initial Alembic migration automatically runs `CREATE EXTENSION IF NOT EXISTS vector`, which Aiven PostgreSQL allows for `avnadmin`).
   - **Aiven for Valkey** (Redis-compatible broker and cache).

2. Copy `.env.example` to `.env` and fill in your credentials:
   ```bash
   cp .env.example .env
   ```
   Paste your Aiven URIs directly into `.env`:
   - `GEMINI_API_KEY=<your_google_gemini_api_key>`
   - `DATABASE_URL=<your Aiven PostgreSQL Service URI, e.g. postgres://avnadmin:...@....aivencloud.com:PORT/defaultdb?sslmode=require>`
   - `SYNC_DATABASE_URL=<same URI with postgresql+psycopg2://...>` (or omit to auto-derive from `DATABASE_URL`)
   - `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` = `<your Aiven Valkey Service URI (rediss://...)>`
   - `JWT_SECRET_KEY=<long_random_secret>`
   - *(Optional)* Download Aiven's `ca.pem` into `infra/certs/ca.pem` and set `AIVEN_CA_CERT_PATH=/app/certs/ca.pem` for strict CA verification.

3. Build and launch the application stack (`backend`, `celery_worker`, `celery_beat`, `frontend`):
   ```bash
   docker compose -f infra/docker-compose.yml up --build
   ```

   *(Optional)* If you prefer local Docker PostgreSQL + Redis instead of Aiven:
   ```bash
   docker compose -f infra/docker-compose.yml -f infra/docker-compose.local.yml up --build
   ```

4. Access the services:
   - **Frontend Dashboard**: http://localhost:3000
   - **Backend API & Swagger Docs**: http://localhost:8000/docs
   - **Health Check**: http://localhost:8000/health

---

## Local Development

### Backend (Python 3.11+)

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run Alembic migrations (against PostgreSQL)
alembic upgrade head

# Start API server
uvicorn app.main:app --reload --port 8000

# Run Celery worker & beat (in separate terminals)
celery -A app.tasks.celery_app:celery_app worker --loglevel=info
celery -A app.tasks.celery_app:celery_app beat --loglevel=info
```

### Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
# Build & typecheck
npm run typecheck && npm run build
```

---

## Deploying for Free (Render + Vercel + Aiven)

1. **Backend (`backend/`) on Render**
   - Use the root [`render.yaml`](./render.yaml) Blueprint (Render dashboard → **New +** → **Blueprint** → select your repo).
   - Fill in the prompted `sync: false` environment variables:
     - `GEMINI_API_KEY`
     - `DATABASE_URL` and `SYNC_DATABASE_URL` (Aiven PostgreSQL)
     - `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` (Aiven Valkey `rediss://...`)
     - `FRONTEND_URL` and `BACKEND_CORS_ORIGINS` (your Vercel URL, e.g. `https://your-app.vercel.app`)

2. **Frontend (`frontend/`) on Vercel**
   - Import the repo in Vercel with **Root Directory** = `frontend`.
   - Set `NEXT_PUBLIC_API_URL=https://<your-render-service>.onrender.com/api/v1`.
   - Redeploy Render (or update `FRONTEND_URL` / `BACKEND_CORS_ORIGINS`) once you have the Vercel domain.
