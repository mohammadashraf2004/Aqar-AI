# Architecture Migration Report — Phase 0

**Project:** AI Real-Estate SaaS (Egyptian market) — MVP
**Baseline:** `mini-rag` tutorial, branch `tut-015` (PGVector checkpoint)
**Date:** 2026-08-26
**Status:** Analysis only. No code changed. This report gates Phase 1.

---

## 0. Executive summary

The existing repository is a **single-tenant, hand-rolled RAG service** built on FastAPI +
async SQLAlchemy + Postgres/pgvector. It has a clean provider-factory abstraction for LLMs
and vector stores, a bilingual (AR/EN) prompt-template system, and a working
upload → chunk → embed → retrieve → answer pipeline.

It has **none** of the following that the target spec assumes:

- No LangGraph, no multi-agent orchestration (only `langchain` document loaders are used).
- No real-estate domain model (developers / projects / units / payment plans / leads).
- No PostGIS, no full-text search, no hybrid retrieval.
- No authentication, no users, no roles, no multi-tenant scoping.
- No object storage, no 3D asset handling.
- No voice / Gemini Live.
- No tests. No git repository. No structured logging. No LangSmith.

**Recommended strategy:** incremental refactor on top of the current skeleton. Keep the
provider factories, the template system, the SQLAlchemy/Alembic setup, and the RAG
pipeline internals. Wrap the RAG controller in a `KnowledgeRetrievalService` and add the
real-estate domain, service/repository/tool layers, LangGraph, auth, storage, and voice
around it. Do **not** rewrite.

**Hard blockers to clear before Phase 1 code:**

1. `git init` + baseline commit (currently no version control — no rollback safety).
2. Add a characterization test for the 4 existing NLP endpoints so RAG regressions are visible.
3. Decide the `projects` table naming collision (see §7).

---

## 1. Current architecture

### 1.1 Runtime

```
                 HTTP client (Postman collection only — no UI)
                        │
                        ▼
                  FastAPI app  (src/main.py)
       app.on_event("startup")  → builds singletons on app.*:
         - db_engine / db_client (async SQLAlchemy sessionmaker)
         - generation_client     (LLM factory → OpenAI)
         - embedding_client      (LLM factory → Cohere)
         - vectordb_client       (VectorDB factory → PGVector)
         - template_parser       (AR primary / EN fallback)
                        │
        ┌───────────────┼────────────────┐
        ▼               ▼                ▼
   base_router     data_router      nlp_router
   /api/v1/        /api/v1/data     /api/v1/nlp
                        │
                        ▼
                  Controllers (business logic lives here)
     BaseController · ProjectController · DataController
     ProcessController · NLPController
                        │
                        ▼
                  Models (this is the repository layer,
                          named "Model": async DAO objects)
     ProjectModel · AssetModel · ChunkModel   (via BaseDataModel)
                        │
                        ▼
        Postgres 17 + pgvector 0.8   +   local disk (src/assets/files/<project_id>/)
```

### 1.2 Data model (Alembic: 1 migration, `fee4cd54bd38`)

| Table | Purpose | Key columns |
|---|---|---|
| `projects` | **RAG namespace / tenant anchor.** Not a real-estate project. | `project_id` (int PK, autoincr), `project_uuid`, timestamps |
| `assets` | Uploaded source files (metadata only; bytes on local disk) | `asset_id`, `asset_uuid`, `asset_type`, `asset_name`, `asset_size`, `asset_config` (jsonb), `asset_project_id` FK |
| `chunks` | Text chunks produced from assets | `chunk_id`, `chunk_uuid`, `chunk_text`, `chunk_metadata` (jsonb), `chunk_order`, `chunk_project_id` FK, `chunk_asset_id` FK |
| `collection_<vec_size>_<project_id>` | **Dynamically created per namespace** by `PGVectorProvider`. Raw SQL DDL. | `id` bigserial, `text`, `vector vector(N)`, `metadata` jsonb, `chunk_id` FK → `chunks.chunk_id`; optional HNSW index above `VECTOR_DB_PGVEC_INDEX_THRESHOLD` |

`Alembic env.py` imports only `SQLAlchemyBase` from `schemes`; models are not imported there,
so **autogenerate does not see the models** — migrations are effectively hand-maintained.

### 1.3 RAG pipeline

| Step | Endpoint | Code path |
|---|---|---|
| Upload | `POST /api/v1/data/upload/{project_id}` | `DataController.validate_uploaded_file` → stream to disk → `AssetModel.create_asset` |
| Process | `POST /api/v1/data/process/{project_id}` | `ProcessController.get_file_content` (LangChain `TextLoader` / `PyMuPDFLoader`) → `process_simpler_splitter` → `ChunkModel.insert_many_chunks` |
| Index | `POST /api/v1/nlp/index/push/{project_id}` | `NLPController.index_into_vector_db` → `embedding_client.embed_text` → `PGVectorProvider.insert_many` (batched) → HNSW index when row count ≥ threshold |
| Search | `POST /api/v1/nlp/index/search/{project_id}` | embed query → `PGVectorProvider.search_by_vector` (`1 - (vector <=> :q)` cosine score) |
| Answer | `POST /api/v1/nlp/index/answer/{project_id}` | retrieve → build prompt from `templates/locales/<lang>/rag.py` → `generation_client.generate_text` |
| Info | `GET /api/v1/nlp/index/info/{project_id}` | table + row-count introspection |

### 1.4 Provider abstractions (clean, keep these)

- **LLM:** `LLMInterface` + `LLMProviderFactory` + `OpenAIProvider`, `CoHereProvider`.
  Generation default `gpt-4o-mini`; embeddings default Cohere `embed-multilingual-*`
  (`.env.example` = light/384; docker env = v3.0/1024 — **inconsistent**).
- **Vector DB:** `VectorDBInterface` + `VectorDBProviderFactory` + `PGVectorProvider`,
  `QdrantDBProvider`. Backend selected by `VECTOR_DB_BACKEND` (default `PGVECTOR`).
- **Templates:** `TemplateParser` loads `locales/<lang>/<group>.py` `string.Template`
  objects; AR + EN `rag` group present.

### 1.5 Infrastructure

- **Docker Compose:** `fastapi`, `nginx`, `pgvector` (`pgvector/pgvector:0.8.0-pg17`),
  `qdrant` (running but unused with the PGVECTOR backend), `prometheus`, `grafana`,
  `node-exporter`, `postgres-exporter`.
- **Observability:** Prometheus middleware in `utils/metrics.py` (request count + latency),
  `/metrics` behind an obscured path, Grafana dashboards. No LangSmith. No structured logs
  (uses the `uvicorn.error` logger directly).
- **CI/CD:** `.github/.workflows/deploy-develop.yml` — note the **misnamed directory**
  (`.github/.workflows` not `.github/workflows`), so the workflow almost certainly never
  runs. Deploy is SSH + `systemctl restart minirag.service`.
- **Config:** `helpers/config.py` — `pydantic-settings` v2 `BaseSettings`, old-style
  inner `Config`, no `lru_cache` on `get_settings()`, API keys as plain `str`.

### 1.6 Leftover MongoDB debt

The project migrated Mongo → Postgres earlier. Residue remains:

- `requirements.txt`: `motor==3.4.0`, `pydantic-mongo==2.3.0`.
- `models/ChunkModel.py`: `from bson.objectid import ObjectId`, `from pymongo import InsertOne` (unused), `ObjectId` used only as a type hint.
- `models/AssetModel.py`: `from bson import ObjectId` (unused).

---

## 2. Components that can be reused (keep as-is or extend)

| Component | Reuse verdict | Notes |
|---|---|---|
| `LLMInterface` / `LLMProviderFactory` / `OpenAIProvider` / `CoHereProvider` | **Reuse + extend** | Add a `GeminiProvider` for text; the Live API gets its own service (§9). Make SDK calls non-blocking. |
| `VectorDBInterface` / `VectorDBProviderFactory` / `PGVectorProvider` | **Reuse + extend** | Add metadata-filter + FTS-hybrid methods. Standardize on pgvector; keep Qdrant provider as optional, drop the container from default compose. |
| `TemplateParser` + `locales/` | **Reuse + extend** | Add `router`, `property`, `investment`, `voice` prompt groups in AR + EN. This is the single source of prompt text — keep prompts here, not in code. |
| Async SQLAlchemy engine/session setup (`main.py`) + Alembic scaffold | **Reuse** | Move engine creation into a `lifespan` handler; wire Alembic to model metadata. |
| `ProcessController` chunking pipeline + LangChain loaders | **Reuse + fix** | Good enough for document ingestion. Fix the splitter bugs (§8). Keep `PyMuPDFLoader` / `TextLoader`; add DOCX/XLSX loaders. |
| `BaseDataModel` + `*Model` async DAO pattern | **Reuse as the repository layer** | Rename conceptually to `repositories/`; same pattern (`create_instance`, `async with session`). |
| Prometheus middleware (`utils/metrics.py`) | **Reuse + extend** | Add agent/tool/retrieval/voice metrics. Protect `/metrics` properly. |
| Docker Compose infra (`pgvector`, `nginx`, prometheus/grafana stack) | **Reuse + extend** | Add `minio` (object storage) and optionally `redis`. Bump Postgres image to one with PostGIS or install the extension. |
| `assets` table concept | **Reuse as the pattern** for the new `documents` and `unit_visualizations` tables (metadata in PG, bytes in object storage). |
| RAG prompt structure (`system` / `document` / `footer`) | **Reuse** | Feeds the RAG agent's `search_project_knowledge` tool. |
| Bilingual design (AR primary) | **Reuse** | Core product requirement; the scaffolding already exists. |

---

## 3. Components that need modification

| Component | Change |
|---|---|
| `src/main.py` | Replace `app.on_event` with `lifespan`. Register the LangGraph app, auth dependencies, storage client, Redis (optional), new routers. Add request-ID + structured-logging middleware. |
| `helpers/config.py` | Add all new env vars (§10). Migrate to `model_config = SettingsConfigDict(...)`. Wrap keys in `SecretStr`. Add `@lru_cache` to `get_settings()`. Resolve the embedding-model/size inconsistency between `.env.example` and `docker/env/.env.example.app`. |
| `NLPController` | Extract RAG logic into `services/knowledge/KnowledgeRetrievalService`. Keep the controller thin or delete it. Fix the shared-mutable-`chat_history` bug and the `construct_prompt` list mutation in providers. |
| `routes/nlp.py`, `routes/data.py` | Thin out — routes should validate + delegate to a service. No batching/orchestration loops in handlers. |
| `PGVectorProvider` | Add: `search_hybrid(vector, query_text, filters, limit)` combining pgvector + `tsvector` FTS with Reciprocal Rank Fusion; metadata filtering (`developer_id`, `project_id`, `document_type`, `language`, `page`). Keep per-namespace tables for now; single-table migration is a later optimization (§8). |
| `ProcessController.process_simpler_splitter` | Fix: `if len(current_chunk) >= 0` is always true → emits a trailing empty chunk. `overlap_size` is accepted but never applied. Preserve page/source metadata (currently discarded — `metadata={}`). |
| Embedding model choice | 384-dim `embed-multilingual-light` is weak for Egyptian-Arabic real-estate jargon. Standardize on `embed-multilingual-v3.0` (1024) **or** `text-embedding-3-large` before ingesting real inventory docs. Changing dimensions later = full re-embed + `vector(N)` column change + index rebuild. Decide now. |
| LLM providers (`generate_text`) | Synchronous OpenAI/Cohere SDK calls run inside async handlers and block the event loop. Switch to async SDK clients or `run_in_executor`. Also add function/tool-calling support (needed by the agents). |
| Alembic `env.py` | Import all model modules so `target_metadata` is complete; switch to async engine config; enable autogenerate. |
| `.github/.workflows/` | Rename to `.github/workflows/`. Add a real CI job: lint + `pytest` + `alembic upgrade head` against a throwaway Postgres/PostGIS/pgvector service. |
| `utils/metrics.py` | Serve `/metrics` on a proper path guarded by an internal-only dependency or network policy; add domain metrics. |
| `docker/docker-compose.yml` | Remove `qdrant` from the default profile. Add `minio` + `createbuckets`. Add `redis` (optional). Ensure PostGIS. |

---

## 4. Components that need to be added

### 4.1 Domain database (see §7 for the migration plan)

`developers`, `projects` (real-estate), `phases`, `units`, `payment_plans`,
`unit_visualizations` (3D metadata), `documents` (RAG source registry),
`users`, `developer_members` (user↔developer + role), `leads`, `viewings`,
`saved_units`, `user_preferences` / `conversations` (shared text+voice state).

Plus: **PostGIS** extension + `geography(Point,4326)` on `projects` with a GIST index;
**FTS** `tsvector` columns + GIN indexes + refresh triggers on `units` and `projects`;
inventory-verification columns on `units`
(`last_verified_at`, `price_verified_at`, `availability_verified_at`, `verification_source`).

### 4.2 Repository layer (`src/repositories/`)

`UnitRepository`, `ProjectRepository`, `DeveloperRepository`, `PhaseRepository`,
`PaymentPlanRepository`, `DocumentRepository`, `LeadRepository`, `ViewingRepository`,
`UserRepository`, `PreferenceRepository`. Same async pattern as today's `*Model` classes.
**Agents and tools never touch repositories directly.**

### 4.3 Service layer (`src/services/`)

| Service | Responsibility |
|---|---|
| `property/PropertySearchService` | Structured + PostGIS + FTS unit/project search; applies availability & freshness rules. |
| `recommendation/RecommendationService` | **Deterministic** weighted scoring (Financial 30 / Location 20 / Unit 15 / Payment 15 / Delivery 10 / Developer 5 / Investment 5, all configurable). Returns `score`, `reasons`, matched/mismatched, `confidence`. The LLM never invents the score. |
| `finance/FinanceService` | **Deterministic** `calculate_payment_plan`, `calculate_affordability`, `calculate_down_payment`, `calculate_monthly_payment`, `calculate_total_cost`. Supports monthly/quarterly/semi-annual/annual/custom + maintenance + balloon. LLM explains, never computes. |
| `investment/InvestmentService` | ROI / rental-yield / price-per-m² / comparables. Deterministic math; outputs tagged FACT / ESTIMATE / ASSUMPTION. |
| `inventory/InventoryService` | Excel/CSV parsing, validation, preview, transactional apply; freshness evaluation. |
| `leads/LeadService` | Lead creation, lead scoring, developer routing. |
| `knowledge/KnowledgeRetrievalService` | The refactored RAG pipeline: hybrid retrieval + metadata filter + rerank + citations. |
| `voice/GeminiLiveService` | Gemini Live sessions, ephemeral tokens, tool bridging, resumption (§9). |
| `storage/StorageService` | S3/MinIO: presigned upload URLs, key management, buckets `models3d/`, `floorplans/`, `images/`, `documents/`. |

### 4.4 Tool layer (`src/tools/`)

Typed wrappers, one call = one service method. `property_tools.py`, `finance_tools.py`,
`investment_tools.py`, `rag_tools.py`, `lead_tools.py`. Minimum set from spec §21:
`search_units`, `get_unit_details`, `get_project_details`, `get_developer_details`,
`get_available_units`, `compare_units`, `compare_projects`, `calculate_payment_plan`,
`calculate_affordability`, `search_project_knowledge`, `calculate_investment_metrics`,
`create_lead`, `request_viewing`, `save_unit`.
**No raw-SQL tool. The LLM never generates SQL.**

### 4.5 Orchestration (`src/graph/`, `src/agents/`)

`real_estate_graph.py` — LangGraph `StateGraph` over a shared `ConversationState`
(`user_id`, `budget`, `down_payment`, `monthly_budget`, `locations`, `bedrooms`,
`purpose`, `selected_units`, language, message history). Nodes: `router` → one or more of
`property_agent` / `rag_agent` / `investment_agent` → `tool_executor` → `aggregate` →
`respond`. Multi-agent paths allowed (not one-agent-only). Postgres checkpointer for
persistence and text↔voice state sharing.

### 4.6 Auth (`src/api/dependencies/`, `src/core/security.py`)

JWT; roles `USER`, `DEVELOPER_ADMIN`, `DEVELOPER_SALES`, `PLATFORM_ADMIN`. Row-scoping:
developer users only see their own developer's projects/units/documents/3D/leads;
platform admin sees all. **Recommend pulling auth forward** — it is a prerequisite for
the voice-token endpoint and the entire developer portal, so build it in Phase 1–2, not
last.

### 4.7 Ingestion (`src/ingestion/`)

Excel/CSV: `pandas` + `openpyxl` → parse → validate (duplicate units, missing project,
invalid price/area/bedrooms/status/dates/payment plan) → normalize → column-map → preview
→ developer confirm → single DB transaction. Report `imported / updated / skipped /
invalid / duplicated`. Never silently drop a row.
Documents: upload → `StorageService` (raw) → parse/chunk/embed → pgvector with metadata →
`documents` row.

### 4.8 Object storage

`minio` container for local dev; S3 in prod. Presigned PUT for developer uploads.
**3D files never enter Postgres and never enter the RAG pipeline** — only a
`unit_visualizations` metadata row (`has_3d`, `object_key`, `model_format`,
`thumbnail_url`, `floor_plan_url`, `virtual_tour_url`, `visualization_status`).

### 4.9 Cross-cutting

- `redis` (optional): response cache, rate limiting, ephemeral session state.
- **LangSmith** tracing (`LANGSMITH_*` env), wrapped around the graph.
- **Structured logging** (`structlog` or `loguru`): JSON logs, request IDs, never log API
  keys or ephemeral tokens.
- **Tests** (`tests/`): `pytest`, `pytest-asyncio`, `testcontainers` (or a compose test
  service) for Postgres+PostGIS+pgvector; deterministic-service unit tests; agent-routing
  tests; RAG grounding tests.

### 4.10 API routes to add (`src/api/routes/`)

`POST /api/v1/chat`, `POST /api/v1/voice/token`, `GET /api/v1/units`,
`GET /api/v1/units/{id}`, `POST /api/v1/units/search`, `GET /api/v1/projects/{id}`,
`GET /api/v1/developers/{id}`, `POST /api/v1/leads`, `POST /api/v1/viewings`,
`POST /api/v1/developer/inventory/import`, `POST /api/v1/developer/units`,
`PATCH /api/v1/developer/units/{id}`, `POST /api/v1/developer/documents`,
`POST /api/v1/developer/3d`.

### 4.11 Frontend (separate workstream, not in this repo)

Chat UI; voice UI (mic permission, PCM16 capture at the Live API sample rate, streaming,
playback, barge-in stops playback, connection/speaking/listening indicators, live
transcript); `Unit3DViewer` (`<model-viewer>` or three.js, GLB/GLTF, lazy-loaded);
property result cards. The MVP "definition of done" includes UI — plan it in parallel.

---

## 5. Components that should be removed

| Item | Reason | Action |
|---|---|---|
| `motor`, `pydantic-mongo` in `requirements.txt` | Mongo era; unused | Delete |
| `from bson ... import ObjectId`, `from pymongo import InsertOne` in `ChunkModel.py` / `AssetModel.py` | Dead imports; `ObjectId` used only as a bogus type hint | Delete; type hints become `int` |
| `qdrant` service in `docker-compose.yml` | Unused with `VECTOR_DB_BACKEND=PGVECTOR`; wastes resources | Move to an optional compose profile |
| `QdrantDBProvider` | Only if we commit fully to pgvector | Keep the file (interface parity) but stop shipping the container; low priority |
| `.github/.workflows/` (misnamed) | Never executes | Delete/rename to `.github/workflows/` with a real pipeline |
| `app.on_event("startup"/"shutdown")` | Deprecated in current FastAPI | Replace with `lifespan` |
| Obscured `/metrics` path hack | Security-by-obscurity | Replace with a guarded route |
| Trailing empty-chunk emission + unused `overlap_size` in `process_simpler_splitter` | Bug + dead param | Fix the splitter |
| Shared mutable default `chat_history: list = []` + in-place `chat_history.append` in providers | Classic Python footgun; cross-request bleed risk | Copy the list; return a new one |
| `INPUT_DAFAULT_*` / `GENERATION_DAFAULT_*` env typos | Cosmetic but permanent if kept | Rename to `DEFAULT` while touching config |

Nothing in the working RAG path is deleted — only dead code, misconfig, and a duplicate
vector backend.

---

## 6. Proposed folder structure

Adopt the spec's structure **inside `src/`**, reusing existing folders where they already
fit (`stores/`, `models/db_schemes/`, `helpers/` → `core/`).

```
src/
├── main.py                     # lifespan wiring, router registration, middleware
├── api/
│   ├── routes/                 # chat, voice, units, projects, developers, leads,
│   │                           #   viewings, developer/* ; (from routes/ today)
│   └── dependencies/           # auth (get_current_user, require_role), db session,
│                               #   get_graph, get_settings
├── agents/
│   ├── router/                 # intent routing → agent selection (multi-agent allowed)
│   ├── property/
│   ├── rag/
│   └── investment/
├── graph/
│   └── real_estate_graph.py    # StateGraph, ConversationState, checkpointer
├── tools/
│   ├── property_tools.py
│   ├── finance_tools.py
│   ├── investment_tools.py
│   ├── rag_tools.py
│   └── lead_tools.py
├── services/
│   ├── property/               # PropertySearchService
│   ├── recommendation/         # RecommendationService (deterministic scoring)
│   ├── finance/                # FinanceService (deterministic math)
│   ├── investment/             # InvestmentService
│   ├── inventory/              # InventoryService (Excel/CSV validate + apply)
│   ├── leads/                  # LeadService (scoring, routing)
│   ├── knowledge/              # KnowledgeRetrievalService (refactored RAG)
│   └── voice/                  # GeminiLiveService
├── repositories/               # Unit/Project/Developer/PaymentPlan/Lead/Document/User…
│                               #   (today's models/*Model.py move here)
├── models/
│   └── db_schemes/             # SQLAlchemy ORM classes (extend today's schemes/)
├── schemas/                    # Pydantic request/response + tool I/O (from routes/schemes/)
├── database/                   # engine, session factory, Alembic config
├── rag/                        # loaders, splitters, embedding, hybrid retrieval, rerank
│                               #   (absorbs ProcessController + PGVector hybrid logic)
├── ingestion/                  # excel_csv/, documents/, validation/
├── voice/
│   └── gemini_live.py          # low-level Live session (SDK), used by services/voice
├── storage/                    # S3/MinIO client, presigned URLs, bucket config
├── stores/                     # KEEP: llm/ + vectordb/ provider factories + templates/
└── core/                       # config (from helpers/), security, logging, metrics, enums
```

Migration is mechanical and staged — do it per phase, not in one commit. Keep import
shims where needed so tests stay green between moves.

---

## 7. Database migration plan

**Guiding rules:** one concern per Alembic revision; every revision reversible; extensions
first; no destructive change to `assets` / `chunks` (RAG must keep working). There is no
production data, so a naming rename now is cheap.

### 7.1 The `projects` name collision — decision

Today `projects` = "RAG namespace". The domain needs `projects` = "real-estate project".

**Recommendation (do it in M1):** rename the legacy table
`projects` → `knowledge_bases` and repoint `assets.asset_project_id` →
`assets.kb_id`, `chunks.chunk_project_id` → `chunks.kb_id`. Then `projects` is free for
the domain. Code touch points (small, enumerated):

- `models/db_schemes/minirag/schemes/project.py` → `KnowledgeBase`
- `models/ProjectModel.py` → `KnowledgeBaseRepository`
- `NLPController.create_collection_name` (uses `project.project_id`)
- `routes/nlp.py`, `routes/data.py` (`get_project_or_create_one`)
- `PGVectorProvider` collection-name format string
- Alembic: `projects` rename + FK column renames + collection-table naming stays
  `collection_<size>_<kb_id>`

Add `knowledge_bases.developer_id` (nullable FK) and `knowledge_bases.project_id`
(nullable FK) so each namespace is attributable once the domain tables exist.

*(Fallback if the rename is judged too risky: name the domain table `re_projects`. Not
recommended — the `re_` prefix leaks everywhere forever.)*

### 7.2 Revision sequence

| Rev | Content |
|---|---|
| **M1** | `CREATE EXTENSION IF NOT EXISTS postgis;` (needs superuser). Confirm `vector`. Rename `projects` → `knowledge_bases` + FK columns (§7.1). Wire Alembic `env.py` to full model metadata. |
| **M2** | `developers` (id, name, description, website, logo_url, contact_information jsonb, reputation_score, timestamps). |
| **M3** | `projects` (domain): id, `developer_id` FK, name, description, city, area, address, `location geography(Point,4326)`, project_type, status, delivery_date, starting_price, timestamps. GIST index on `location`; btree on `(city, area)`, `developer_id`, `status`. |
| **M4** | `phases` (id, `project_id` FK, name, description, status, delivery_date, timestamps). |
| **M5** | `units` (id, `project_id` FK, `phase_id` FK nullable, unit_number, property_type, area, bedrooms, bathrooms, floor, view, finishing, price, currency, status ENUM[available,reserved,sold,unavailable,hidden], delivery_date, maintenance_fee, timestamps). Indexes: `(project_id,status)`, `(bedrooms,price)`, `property_type`, `price`. |
| **M6** | `payment_plans` (id, `project_id` FK, `unit_id` FK nullable, down_payment_percentage, down_payment_amount, installment_frequency ENUM[monthly,quarterly,semi_annual,annual,custom], installment_period_months, installment_amount, balloon_payment, maintenance_percentage, maintenance_amount, total_price, `schedule` jsonb for custom, timestamps). |
| **M7** | Inventory verification: add to `units` — `last_verified_at`, `price_verified_at`, `availability_verified_at`, `verification_source` ENUM[developer_dashboard,developer_api,excel_upload,manual_admin,other]. Partial index on `(status, availability_verified_at)`. |
| **M8** | `unit_visualizations` (id, `unit_id` FK, has_3d, object_key, model_format ENUM[glb,gltf], thumbnail_url, floor_plan_url, virtual_tour_url, visualization_status ENUM[available,processing,unavailable,failed], timestamps). |
| **M9** | `users` (id, email unique, password_hash, full_name, phone, locale, timestamps), `developer_members` (user_id FK, developer_id FK, role ENUM, unique pair). |
| **M10** | `leads` (user_id, budget, down_payment, monthly_budget, preferred_locations jsonb, property_type, bedrooms, purpose, selected_units jsonb, selected_projects jsonb, buying_timeline, lead_score, developer_id FK, status, created_at); `viewings` (lead_id/user_id, unit_id, project_id, requested_at, preferred_slots jsonb, status); `saved_units` (user_id, unit_id, created_at). |
| **M11** | `user_preferences` / `conversations`: shared text+voice state (user_id, session_id, state jsonb, summary, updated_at). Also the LangGraph checkpointer tables (via `langgraph-checkpoint-postgres` migration). |
| **M12** | FTS: `search_vector tsvector` generated columns on `units` and `projects` (english + arabic configs, or `simple` + unaccent), GIN indexes, refresh triggers. |
| **M13** *(later, optional)* | RAG single-table consolidation: `document_chunks` + `document_vectors(vector, metadata jsonb, developer_id, project_id, document_type, language, page)` with HNSW + GIN, replacing per-namespace `collection_*` tables. Backfill from existing tables. Only once retrieval requirements are firm. |

### 7.3 Data migration / backfill

- Seed one `developers` row + one `knowledge_bases` row; link existing `assets` / `chunks`
  / `collection_*` data to them so current RAG content stays queryable.
- Existing per-namespace vector tables keep working unchanged until M13.
- No `units` / `projects` data exists yet — domain tables start empty, filled via the
  developer portal / Excel import in Phase 2.

---

## 8. RAG migration plan

**Objective:** preserve the working pipeline; move it behind a service; make retrieval
hybrid, filtered, and cited; keep RAG out of pricing/availability answers.

### 8.1 Refactor (no behaviour change)

1. Create `services/knowledge/KnowledgeRetrievalService` with methods
   `index_documents`, `retrieve`, `answer`. Move the bodies of
   `NLPController.index_into_vector_db` / `search_vector_db_collection` /
   `answer_rag_question` in verbatim.
2. Add a characterization test hitting `/api/v1/nlp/index/{search,answer}` against a seeded
   namespace **before** touching anything.
3. Delete `NLPController` once routes call the service.

### 8.2 Fix known pipeline defects

- `process_simpler_splitter`: correct the always-true tail condition; actually apply
  `overlap_size`; stop discarding loader metadata (keep `source`, `page`).
- Providers: stop mutating the caller's `chat_history`; remove mutable default arg.
- Make embedding + generation calls non-blocking.

### 8.3 Metadata (added to chunk/vector rows)

`developer_id`, `project_id`, `document_id`, `document_type`
(brochure / faq / policy / spec / contract / amenity / other), `language` (`ar` / `en`),
`page`, `source_name`, `chunk_id`.

### 8.4 Hybrid retrieval

```
query
  → language + filter detection (developer_id / project_id / document_type)
  → parallel:  vector search (pgvector cosine, top-k)
               FTS search    (tsvector, top-k, ar + en configs)
  → merge via Reciprocal Rank Fusion
  → metadata filter
  → rerank  (Cohere Rerank v3 multilingual, or a cross-encoder; optional for MVP)
  → top-n context + citations  → RAG agent
```

Implement as `PGVectorProvider.search_hybrid(...)` + orchestration in the service.

### 8.5 Embedding model

Decide **before ingesting real developer documents**. Recommendation:
`embed-multilingual-v3.0` (1024) — matches the docker env file, far stronger on Arabic
than the 384 light model. Set `EMBEDDING_MODEL_ID` / `EMBEDDING_MODEL_SIZE` consistently
across both env files. Any later change forces a full re-embed + `vector(N)` column
change + index rebuild.

### 8.6 Guardrails

- `search_project_knowledge` returns context + `citations[]` (document name, project,
  developer, page, chunk_id) + `has_support: bool`. When `has_support` is false the agent
  must say "I don't have verified information about that."
- Router keeps price / availability / payment questions away from the RAG agent — those go
  to `PropertySearchService` / `FinanceService`.
- 3D files are never chunked or embedded.

### 8.7 Ingestion wiring (Phase 8)

Developer document upload → `StorageService` stores the raw file → parse (`PyMuPDF` /
DOCX / XLSX) → split → embed → pgvector with the §8.3 metadata → `documents` row with
`status`. Reuse `ProcessController` internals.

---

## 9. Voice integration plan (Gemini Live)

**Objective:** real-time voice that calls the **same** tools/services/DB/RAG as text —
zero duplicated business logic.

### 9.1 New pieces

| Piece | Location | Role |
|---|---|---|
| `GeminiProvider` (text) | `stores/llm/providers/` | Optional: Gemini for text generation via the factory. |
| `voice/gemini_live.py` | `src/voice/` | Thin wrapper over `google-genai` Live sessions: connect, config, send/receive audio, transcription events, tool-call events, resumption handle. |
| `GeminiLiveService` | `services/voice/` | Business orchestration: build tool declarations from the shared tool registry, run the synchronous tool-call loop (Gemini requests → backend executes via the service layer → result returned → Gemini continues), manage session state, resumption, disconnect handling. |
| `POST /api/v1/voice/token` | `api/routes/voice.py` | Auth the user → mint a **short-TTL ephemeral token** (`GEMINI_LIVE_EPHEMERAL_TOKEN_TTL`) → return only that. Never returns the permanent key. Token never logged. |

### 9.2 Model config

`GEMINI_LIVE_MODEL` env, default `gemini-3.1-flash-live-preview`. **Verify the exact
current Live model id against Gemini docs at implementation time** — do not hardcode it
anywhere but config.

### 9.3 Shared state (text ↔ voice)

`ConversationState` (budget, down_payment, monthly_budget, locations, bedrooms, purpose,
selected_units, language, history) persisted in `conversations` / via the LangGraph
Postgres checkpointer, keyed by `user_id` + `session_id`. Voice sessions load and write
the same row, so switching modality preserves preferences.

### 9.4 Tool bridge

One tool registry (`tools/`) produces both:
- LangChain/LangGraph tool objects for the text graph, and
- Gemini `FunctionDeclaration` schemas for the Live session.

Both dispatch into the identical service methods. A tool result shape is defined once.

### 9.5 Session lifecycle

- **Interruption / barge-in:** Live `interrupted` event → frontend flushes queued audio
  immediately → backend processes the new user turn.
- **Resumption:** store the resumption handle; on disconnect, reconnect with it and
  continue. If resumption fails, open a fresh session seeded with a **compact conversation
  summary** (not the full transcript).
- **Transcription:** enable input + output transcription. Store transcripts only with user
  consent; **do not store raw audio** by default. Transcripts feed history / lead
  qualification / analytics.

### 9.6 Voice system prompt

Dedicated `voice` template group (AR + EN): concise, consultative tone, one or two
questions at a time, natural AR⇄EN switching, explains real-estate terms, **never invents
inventory, never asserts availability without a tool result, never does financial
arithmetic itself**.

### 9.7 Security checklist

`GEMINI_API_KEY` server-only; ephemeral token short TTL; user authenticated before mint;
tokens never logged; rate-limit `/voice/token`.

### 9.8 Frontend (separate workstream)

Mic permission → PCM16 capture at the Live sample rate → stream → playback → barge-in
stops playback on `interrupted` → connection/listening/speaking indicators → live
transcript. No STT→LLM→TTS pipeline — Live handles it end to end.

---

## 10. Risks and technical debt

### 10.1 Blockers (clear before Phase 1)

| # | Risk | Mitigation |
|---|---|---|
| B1 | **No git repository** — no history, no rollback, no review. | `git init`, `.gitignore` (confirm `.env`, `assets/files/`, `qdrant_db/` ignored), baseline commit, branch-per-phase. |
| B2 | **Zero tests** — every refactor is blind. | Add characterization tests for the 4 NLP endpoints + upload/process before moving code. |
| B3 | **`projects` name collision** (§7.1). | Decide rename vs `re_` prefix in M1. Recommend rename. |
| B4 | **PostGIS not installed**; image is `pgvector/pgvector:pg17` (no PostGIS). | Install `postgis` extension in M1 (needs superuser) or switch to an image bundling both (e.g. `postgis/postgis` + `pgvector` build, or `imresamu/postgis`+vector). Validate in CI. |

### 10.2 High

| # | Risk | Notes / mitigation |
|---|---|---|
| H1 | Synchronous OpenAI/Cohere SDK calls block the async event loop; will not survive concurrent voice + chat load. | Async SDK clients or `run_in_executor`; load-test. |
| H2 | Embedding lock-in at 384 dims; `embed-multilingual-light` weak for Egyptian-Arabic real-estate jargon. | Pick `embed-multilingual-v3.0` (1024) now; re-embedding later is expensive (§8.5). |
| H3 | Auth is scheduled last in the spec but is a prerequisite for voice tokens and the developer portal. | Pull JWT + roles into Phase 1–2. |
| H4 | LLM cost/latency blow-up: multi-agent graph × voice × rerank. | LangSmith from day one; token budgets; cache; keep `gpt-4o-mini` / flash defaults; cap agent hops. |
| H5 | Alembic autogenerate not wired to models → schema drift between ORM and migrations. | Fix `env.py` in M1; add a CI check that `alembic revision --autogenerate` is empty. |
| H6 | Dynamic `CREATE TABLE collection_<id>` from app code via f-string. Safe only while `<id>` is a validated int. | Never let a user-supplied string reach the collection name; assert int. Prefer M13 single-table. |
| H7 | No object storage yet — 3D and document uploads have nowhere to land. | Add MinIO to compose in Phase 8 (earlier if 3D work starts). |
| H8 | Frontend entirely absent though the MVP DoD needs chat UI + voice UI + 3D viewer. | Staff a parallel frontend track; backend exposes stable contracts early. |

### 10.3 Medium

| # | Risk | Notes |
|---|---|---|
| M1 | `.github/.workflows/` misnamed → CI/CD never runs; deploy is SSH + `systemctl`. | Rename; add real pipeline; containerize deploy. |
| M2 | Dead Mongo deps (`motor`, `pydantic-mongo`, `bson`, `pymongo`) inflate the image and mislead. | Remove (§5). |
| M3 | `qdrant` container runs unused. | Optional compose profile. |
| M4 | Deprecated `app.on_event`, pydantic v1 `.dict()`, inner `Config`. | Upgrade during the `main.py` / config refactor. |
| M5 | `get_settings()` not cached; instantiated per request and per controller. | `@lru_cache`. |
| M6 | Splitter bugs: trailing empty chunk, unused `overlap_size`, dropped page metadata. | Fix in §8.2. |
| M7 | Shared mutable default `chat_history=[]` + in-place mutation in providers → cross-call bleed. | Copy list; return new. |
| M8 | Secrets: `.env.example` files ship realistic key prefixes; keys stored as plain `str`. | `SecretStr`; keep `.env` gitignored; secret scanning in CI. |
| M9 | `/metrics` on an obscured path (security by obscurity). | Guard with an internal dependency / network policy. |
| M10 | Env inconsistency: `.env.example` = embed light/384, `docker/env/.env.example.app` = v3.0/1024. | Unify (ties to H2). |
| M11 | Local-disk file storage under `src/assets/files/` — not durable, not multi-instance safe. | Move raw files to object storage during ingestion refactor. |
| M12 | Gemini Live model id / API surface is preview and moves. | Config-only; verify at implementation; wrap SDK behind `voice/gemini_live.py`. |

### 10.4 Debt to track (non-blocking)

- `RetrievedDocument` Pydantic model lives in `db_schemes` next to ORM classes — move to `schemas/`.
- No pagination contract standard across routes.
- `ResponseSignal` string enum instead of proper HTTP problem responses.
- `template_parser` uses `__import__` on a per-call basis — fine, but cache modules.
- No rate limiting anywhere.
- No `alembic` async template — offline/online split still sync.

---

## 11. Recommended execution order (maps to spec §47)

| Phase | Scope | Exit criteria |
|---|---|---|
| **0** | *This report* + `git init` + characterization tests + folder-structure skeleton (empty packages, import shims). | RAG endpoints still green under tests; repo under version control. |
| **1** | DB: extensions, `projects`→`knowledge_bases` rename, `developers`/`projects`/`phases`/`units`/`payment_plans`/verification/`unit_visualizations`/`users`/`leads` (M1–M11). Alembic autogenerate wired. **JWT + roles** (pulled forward). | `alembic upgrade head` clean on a fresh PostGIS+pgvector DB; auth dependencies usable. |
| **2** | Developer inventory: repositories + `InventoryService` + manual CRUD routes + Excel/CSV import (validate/preview/apply). | Import a sample sheet; `imported/updated/skipped/invalid/duplicated` report correct; invalid rows never silently dropped. |
| **3** | Search: `PropertySearchService` — structured filters + PostGIS radius + FTS (M12). | `search_units(location, bedrooms, max_price, has_3d, …)` returns correct, availability-filtered results. |
| **4** | `FinanceService` — deterministic payment plan / affordability / totals, all frequencies + maintenance + balloon. | Unit tests cover each schedule type; numbers match hand calculations. |
| **5** | `RecommendationService` — configurable weighted scoring, reasons, confidence. | Unavailable/stale units never recommended; preference changes reorder results; 3D preference honoured. |
| **6** | RAG refactor into `KnowledgeRetrievalService` + hybrid retrieval + metadata filter + citations. | Characterization tests still pass; answers carry citations; no-support → explicit "no info". |
| **7** | LangGraph: `ConversationState`, router, property/rag/investment agents, tool layer, checkpointer. `POST /api/v1/chat`. | Routing tests pass (property-only; investment+RAG; property+investment). Multi-agent paths work. |
| **8** | Developer portal: document upload → ingestion, 3D upload → object storage, inventory management UI-facing routes. MinIO in compose. | 3D metadata row created, file in bucket, never in PG/RAG; document searchable via RAG. |
| **9** | Voice: `GeminiLiveService`, `/voice/token`, tool bridge, shared state, interruption, resumption, transcription. | Voice call books a viewing end-to-end using the same tools as text; key never leaves backend. |
| **10** | Leads: scoring, viewing requests, developer routing. | Buying intent → scored lead → routed to the right developer. |
| **11** | Testing + observability: LangSmith, structured logs, domain metrics, CI pipeline. | Coverage on all deterministic services; dashboards for latency/tool calls/voice errors. |

Per spec §50, each phase: inspect → reuse → smallest clean change → run tests → fix
regressions → document → next.

---

## 12. Open decisions for the product owner

1. **Embedding model** — `embed-multilingual-v3.0` (1024) vs `text-embedding-3-large`
   vs stay on light/384. (Recommend v3.0; decide before Phase 6.)
2. **`projects` rename** — rename legacy to `knowledge_bases` (recommended) vs `re_`
   prefix on the domain table.
3. **Vector storage** — keep per-namespace `collection_*` tables (works today) vs
   consolidate to a single filtered `document_vectors` table (M13). Recommend deferring
   consolidation to after Phase 6.
4. **Postgres image** — install PostGIS into `pgvector/pgvector` vs adopt an image that
   bundles both PostGIS and pgvector.
5. **Redis** — include now for session/cache/rate-limit, or defer until load requires it.
6. **Text LLM for agents** — stay OpenAI `gpt-4o-mini`, or use Gemini for text too
   (single vendor with voice).
7. **Rerank in MVP** — include Cohere Rerank in hybrid retrieval now, or ship without and
   add later.
8. **Auth timing** — confirm pulling JWT+roles into Phase 1 (recommended) vs spec's
   original late placement.
```
