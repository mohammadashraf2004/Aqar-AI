# AI Real-Estate SaaS (MVP)

Egyptian AI-powered real-estate customer-service & recommendation platform — text
and real-time voice. Migrated from the `mini-rag` tutorial (see `LICENSE` and the
git baseline commit); the original course README is preserved in git history.

## Where things are

| Doc | Purpose |
|---|---|
| `docs/ARCHITECTURE_MIGRATION_REPORT.md` | Phase 0 analysis of the original code + full migration plan |
| `docs/DECISIONS.md` | Locked architecture decisions (D1–D12) |
| `docs/PROGRESS.md` | Phase-by-phase status — **start here** |

## Architecture (target)

```
text ─┐                        ┌─ Property Agent ─┐
      ├─ FastAPI ─ LangGraph ──┼─ RAG Agent ──────┼─ tools ─ services ─ repositories ─┐
voice ┘  (Gemini Live)  router └─ Investment Agent┘                                    │
                                                                                       ▼
        PostgreSQL + PostGIS + pgvector   ·   Object storage (S3/MinIO)   ·   Redis
```

Principle: **PostgreSQL is the source of truth** for inventory/pricing; **RAG** answers
unstructured project/developer questions; **deterministic services** do all finance and
recommendation math; the LLM only decides which tools to call.

## Local development

Requires Python 3.10 and Docker.

```bash
# 1. environment
conda create -n realestate-mvp python=3.10 -c conda-forge
conda activate realestate-mvp
pip install -r requirements-dev.txt

# 2. infra (Postgres w/ pgvector+PostGIS, MinIO, Redis, Prometheus, Grafana)
cd docker
cp env/.env.example.app      env/.env.app
cp env/.env.example.postgres env/.env.postgres
cp env/.env.example.grafana  env/.env.grafana
docker compose up -d postgres redis minio minio-setup

# 3. app config
cd ../src
cp .env.example .env          # set OPENAI_API_KEY / COHERE_API_KEY / GEMINI_API_KEY

# 4. migrate + seed
alembic upgrade head
python -m scripts.seed        # admin@example.com / admin12345

# 5. run
uvicorn main:app --reload --port 5000
```

Open http://localhost:5000/docs.

## Tests

```bash
pytest                 # from repo root; DB tests skip if no database is reachable
pytest -m unit         # fast, no infra
ruff check src tests
```

## Status

**MVP backend complete** — all 11 phases (`docs/PROGRESS.md`), **151 tests
passing**, ruff clean, migrations reversible with zero ORM drift. Definition-of-
done checklist in `docs/DONE.md`; voice client contract in `docs/VOICE.md`.

Needs a frontend (chat / voice UI, 3D viewer) and real API keys
(`OPENAI_API_KEY`, `COHERE_API_KEY`, `GEMINI_API_KEY`) for live LLM + voice.
The legacy RAG endpoints (`/api/v1/nlp/*`, `/api/v1/data/*`) are still mounted
and now run on the migrated schema; retire them once the frontend no longer
calls them.

1 · Backend (the SecretStr crash is fixed)


cd "/mnt/d/realstate agent/mini-rag-tut-015/src"
conda activate realstate
uvicorn main:app --host 0.0.0.0 --port 5000 --reload
Wait for Application startup complete. → check http://localhost:5000/docs

2 · Developer portal


cd "/mnt/d/realstate agent/mini-rag-tut-015/frontend/portal"
npm run dev
Open http://192.168.246.42:3001 — not localhost:3001. That port's WSL relay is broken; the IP works (I verified: login form renders, route guards redirect correctly).

3 · Buyer mobile app


cd "/mnt/d/realstate agent/mini-rag-tut-015/frontend/mobile"
npx expo start -c
Press w → http://localhost:8081 (this port's forwarding does work). First bundle after -c takes 2–4 min; after that it's seconds.
