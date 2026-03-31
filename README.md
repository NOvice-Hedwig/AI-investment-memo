# AI Investment Memo Copilot

A GitHub-ready monorepo for a production-style AI diligence workstation.

## What changed in this upgraded version
- Live company profile retrieval from Yahoo Finance search + quote summary endpoints
- Recent public-news retrieval through Google News RSS
- OpenAI-backed synthesis and critic passes
- Redis cache for repeated company queries
- RQ background jobs so memo generation runs outside the request thread
- Animated search / refresh state transitions in the Next.js UI
- Still no auth, no login/register, and no social features

## Stack
- Frontend: Next.js 14 + TypeScript + Framer Motion
- Backend: FastAPI + Python 3.14
- Jobs: Redis + RQ
- LLM: OpenAI Python SDK
- Retrieval: Yahoo Finance + Google News RSS + Wikipedia summary fallback

## Repo structure
```
ai-investment-memo-copilot/
  frontend/
  backend/
```

## Local run in VS Code

### 0) Recommended Python version
Use **Python 3.14** for the backend virtual environment.

### 1) Start Redis
You need Redis running locally. The simplest path is Docker Desktop:

```bash
docker run -d --name memo-redis -p 6379:6379 redis:7-alpine
```

### 2) Backend API
```bash
cd backend
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8000
```

### 3) Background worker
In a second backend terminal:
```bash
cd backend
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate
python -m app.worker
```

### 4) Frontend
In a third terminal:
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

## Environment variables

### Backend
Copy `backend/.env.example` to `backend/.env`.

```env
APP_ENV=development
FRONTEND_ORIGIN=http://localhost:3000
REDIS_URL=redis://localhost:6379/0
QUEUE_NAME=memo-jobs
CACHE_TTL_SECONDS=1800
RESULT_TTL_SECONDS=3600
POLL_INTERVAL_SECONDS=1.5
OPENAI_API_KEY=
OPENAI_MODEL=gpt-5-mini
USE_MOCK_LLM=true
```

Notes:
- `USE_MOCK_LLM=true` lets you run the full workflow without an OpenAI key.
- Set `USE_MOCK_LLM=false` and provide `OPENAI_API_KEY` to enable real OpenAI calls.

### Frontend
Create `frontend/.env.local` from the example:

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
NEXT_PUBLIC_POLL_INTERVAL_MS=1500
```

## Docker Compose
You can also run the full stack with Docker:

```bash
docker compose up --build
```

That starts:
- Redis
- FastAPI backend
- RQ worker
- Next.js frontend

## API shape

### Create memo job
`POST /api/jobs`

```json
{ "query": "NVIDIA" }
```

### Poll memo job
`GET /api/jobs/{job_id}`

### Health check
`GET /api/health`

## Deployment notes

### Frontend
- Push the repo to GitHub
- Import `frontend/` into Vercel
- Set `NEXT_PUBLIC_API_BASE_URL` to your deployed backend URL

### Backend
Deploy `backend/` to Render, Railway, Fly.io, or ECS.

Recommended process types in production:
- **web**: `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **worker**: `python -m app.worker`

### Redis
Use a managed Redis provider such as Redis Cloud, Upstash Redis, or your cloud provider's managed service.

## Key trade-offs
- **RQ instead of Kafka**: simpler to run and enough for this MVP. Kafka only becomes worth it when you need high-throughput event streaming, multiple consuming services, or cross-service replay.
- **Polling instead of websockets/SSE**: easier deployment and enough for a first production-style version.
- **Yahoo Finance + Google News RSS retrieval**: fast and practical for a public-data MVP, but not a substitute for SEC filings, transcripts, or premium data APIs.
- **OpenAI JSON prompting instead of a stricter structured-output wrapper**: more portable and easier to debug, but slightly less rigid than a fully typed schema enforcement layer.

## Suggested next upgrades
- Add SEC filings and earnings-call transcript retrieval
- Add PostgreSQL for report persistence and memo history
- Add SSE or websockets for live workflow updates instead of polling
- Add observability (structured logs, job metrics, tracing)
- Add export to PDF and compare-two-companies mode
