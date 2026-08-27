# Architecture Decisions

Locked decisions for the AI Real-Estate SaaS MVP migration. Each resolves an open
question from `ARCHITECTURE_MIGRATION_REPORT.md` §12. Supersede here (with a dated note),
never silently in code.

| # | Decision | Rationale | Cost if reversed |
|---|---|---|---|
| D1 | **Embeddings: Cohere `embed-multilingual-v3.0` @ 1024 dims.** Configurable via `EMBEDDING_MODEL_ID` / `EMBEDDING_MODEL_SIZE`. | Strong Egyptian-Arabic + English retrieval; matches the docker env file already. | Full re-embed + `vector(N)` column change + index rebuild. Decided before any real ingestion. |
| D2 | **Rename legacy `projects` → `knowledge_bases`.** The real-estate domain claims `projects`. `chunk_project_id`→`chunk_kb_id`, `asset_project_id`→`asset_kb_id`. Vector tables become `collection_<size>_<kb_id>`. | Removes a permanent naming collision; no production data to protect. | One migration + ~6 code references. Done in migration `0002`. |
| D3 | **Keep per-namespace `collection_<size>_<kb_id>` vector tables.** Consolidation to a single filtered `document_vectors` table is deferred (tracked, post–Phase 6). | Works today; consolidation is an optimization, not a blocker. | A backfill migration later. |
| D4 | **Postgres image = `pgvector/pgvector:pg17` + PostGIS** installed via `docker/postgres/Dockerfile`. Extensions: `vector`, `postgis`, `pg_trgm`, `unaccent`. | One image, both capabilities, pinned. | Rebuild image; no data change. |
| D5 | **Redis included in compose now.** Used for the shared conversation/preference cache and rate limiting; optional at runtime (`REDIS_URL` unset → in-process fallback). | Cheap to add; conversation state + `/voice/token` rate limiting need it soon. | Remove a container. |
| D6 | **Text generation stays OpenAI `gpt-4o-mini` by default.** A `GeminiProvider` is added to the LLM factory (text) and Gemini powers voice. Switchable via `GENERATION_BACKEND`. | Keeps the working path; single vendor available for voice + optionally text. | Config change only. |
| D7 | **Reranking is behind a flag, off by default** (`RERANK_ENABLED=false`, `RERANK_BACKEND=COHERE`). Hybrid retrieval merges vector + FTS via Reciprocal Rank Fusion; rerank is an optional final stage. | Ship hybrid retrieval without a hard dependency on a rerank quota; enable when tuned. | Flip a flag. |
| D8 | **Auth (JWT + roles) is built in Phase 1**, not last. Roles: `USER`, `DEVELOPER_ADMIN`, `DEVELOPER_SALES`, `PLATFORM_ADMIN`. Developer rows are scoped by `developer_id`. | Prerequisite for `/voice/token` and every developer-portal route. | N/A — foundational. |
| D9 | **One shared SQLAlchemy declarative base + one Alembic environment** at `src/alembic/`. Legacy `minirag/` schemes are migrated onto it. **Clean baseline**: the tutorial's `fee4cd54bd38` migration is dropped (no production data; hard fork into a new product). History starts at `6ddabd2db29f` (`initial real-estate schema`). | A single migration graph; autogenerate sees every model; no legacy rename dance in history. | N/A — foundational. |
| D10 | **Additive refactor.** New packages (`core/`, `repositories/`, `services/`, `tools/`, `agents/`, `graph/`, `ingestion/`, `storage/`, `voice/`) are added under `src/`. Existing `controllers/`, `routes/`, `stores/` keep working until each is superseded phase-by-phase, then removed. | Preserves the working RAG endpoints throughout (report §1, §50). | N/A. |
| D11 | **Money = integer piastres** (`BIGINT`), currency `CHAR(3)` default `EGP`. No floats for money anywhere. Areas = `NUMERIC(10,2)` m². | Deterministic finance math; no rounding drift. | Data migration. |
| D12 | **Python 3.10**, managed in the `realestate-mvp` conda env. `psycopg[binary]` (v3) replaces `psycopg2`; `motor`/`pydantic-mongo` removed. | Async-first driver, no Windows build pain, matches SQLAlchemy 2.0 async. | Dependency swap. |

## Naming conventions

- Tables: singular is avoided; use plural snake_case (`units`, `payment_plans`).
- PKs: `id BIGINT` identity. FKs: `<table_singular>_id`.
- Timestamps: `created_at` (server default `now()`), `updated_at` (`onupdate`).
- Enums: Postgres native `ENUM` types, lowercase values.
- Money: `*_piastres BIGINT`; helper converts to/from EGP for display only.
- Geo: `geography(Point, 4326)` column named `location`; GIST index.
- FTS: `search_vector tsvector` generated column; GIN index; `arabic`/`english`/`simple` configs.
