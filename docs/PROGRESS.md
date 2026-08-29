# Migration progress

Tracks the phased plan from `ARCHITECTURE_MIGRATION_REPORT.md` §11 / spec §47.
Decisions are in `DECISIONS.md`.

| Phase | Scope | Status |
|---|---|---|
| 0 | Analysis, git, env, folder skeleton, dev tooling, characterization/unit tests | ✅ done |
| 1 | Database: full domain schema + PostGIS + Alembic baseline; JWT + roles + auth API | ✅ done |
| 2 | Developer inventory: repositories, CRUD, Excel/CSV import + validation | ✅ done |
| 3 | Search: structured + PostGIS + FTS (`PropertySearchService`) | ✅ done |
| 4 | Finance: deterministic payment-plan / affordability | ✅ done |
| 5 | Recommendation: weighted deterministic scoring | ✅ done |
| 6 | RAG refactor → `KnowledgeRetrievalService`, hybrid retrieval, citations | ✅ done |
| 7 | LangGraph: router + property/rag/investment agents, shared state, tools | ✅ done |
| 8 | Developer portal: document ingestion, 3D upload → object storage | ✅ done |
| 9 | Voice: Gemini Live, ephemeral tokens, tool bridge, resumption | ✅ done (backend; live audio needs a key + frontend) |
| 10 | Leads: scoring, viewing requests, developer routing | ✅ done |
| 11 | Testing + observability: LangSmith, structured logs, domain metrics, CI | ✅ done |

## Phase 0 — done

- `git init`, baseline commit on `master`, work on `feat/real-estate-mvp`.
- `.gitattributes` (LF), root `.gitignore` (secrets, data, caches).
- `realestate-mvp` conda env (Python 3.10); `src/requirements.txt` rewritten
  (psycopg3, langgraph, google-genai, boto3, pandas, structlog…; motor/pydantic-mongo removed);
  `requirements-dev.txt` (pytest, ruff, mypy, factory-boy).
- Folder skeleton under `src/` per report §6: `core/ database/ repositories/ services/*
  tools/ agents/* graph/ ingestion/* storage/ voice/ api/*` (+ `__init__.py`).
- `pyproject.toml`: ruff + pytest + mypy config.
- Dead code removed: legacy `minirag/` schemes+alembic, `models/enums/DataBaseEnum.py`,
  Mongo imports in `ChunkModel`/`AssetModel`.
- Tests: `tests/` with `test_money`, `test_enums`, `test_security`, `test_app_smoke`,
  `test_schema_migrations` (DB tests self-skip when no DB). **26 passing.**

## Phase 1 — done so far

- `core/config.py` — one grouped `Settings`, `SecretStr` keys, `@lru_cache`,
  CWD-independent `.env` resolution, computed async/sync DB URLs.
- `core/enums.py` — every domain enum (lowercase-valued `StrEnum`).
- `core/money.py` — integer-piastres money helpers (D11).
- `core/logging.py` — structlog, secret redaction.
- `core/security.py` — argon2/bcrypt hashing, JWT access/refresh encode+decode.
- `database/base.py` (shared `Base`, naming convention, PK/Timestamp mixins),
  `database/session.py` (async engine, `get_db`, `session_scope`).
- `models/db_schemes/` — 16 ORM models: developers, projects, phases, units,
  payment_plans, unit_visualizations, documents, knowledge_bases (was `projects`, D2),
  assets, chunks, users, developer_members, leads, viewings, saved_units, conversations.
  PostGIS `geography` on projects; inventory-verification columns on units;
  legacy read-alias properties for the still-mounted RAG routes.
- `src/alembic/` — async-aware env pulling URL+metadata from the app; hand-finished
  baseline migration `6ddabd2db29f` (extensions + shared ENUM pre-create).
  `alembic upgrade head` / `downgrade base` both clean; ORM matches head (drift test green).
- `docker/postgres/` — `pgvector + PostGIS` image (`realestate-postgres:17`), initdb extensions.
- `main.py` — `lifespan` (was deprecated `on_event`); legacy RAG routers still mounted;
  hook for `api.router` when it lands.

### Phase 1 — also done

- `repositories/`: `BaseRepository` (generic async), `UserRepository`,
  `DeveloperMemberRepository`, `DeveloperRepository`.
- `services/auth/service.py`: register / authenticate / issue+refresh tokens.
- `api/dependencies/auth.py`: `get_current_user`, `require_role`,
  `require_platform_admin`, `current_developer_id` (developer row scoping).
- `api/routes/`: `auth` (register, login [OAuth2 + JSON], refresh, me),
  `health` (`/healthz`, `/readyz`). Aggregated in `api/router.py`, mounted by `main`.
- `schemas/`: `auth`, `common`.
- `scripts/seed.py`: idempotent platform-admin + demo-developer seed.
- `docker/`: compose rebuilt — `realestate-postgres` (pgvector+PostGIS) + `minio`
  (+ bucket setup) + `redis`; qdrant removed; app entrypoint/Dockerfile updated
  for the new alembic location.
- 32 tests passing (6 auth-flow against the dev DB).

## Phase 2 — done

- `repositories/`: `ProjectRepository`, `PhaseRepository`, `UnitRepository`,
  `UnitVisualizationRepository`, `PaymentPlanRepository` (+ eager-load helpers).
- `core/money.py`: `parse_money_egp` — lenient sheet parser ("8.2M", "1,200,000",
  Arabic-Indic digits, "EGP 500k", …).
- `services/inventory/service.py`: `InventoryService` — project/phase/unit/
  payment-plan CRUD, developer-scoped ownership checks, **inventory-verification
  stamping** (`last_verified_at` / `price_verified_at` / `availability_verified_at`
  / `verification_source`); `is_fresh()` + `availability_label()` (report §40).
- `ingestion/excel_csv/units.py`: header alias map (en + ar), per-cell
  normalisation, status/type/finishing alias tables, date + quarter parsing.
- `services/inventory/importer.py`: `InventoryImporter` — parse → normalise →
  validate → dedupe (in-file + vs DB) → preview (`dry_run`) or commit (one txn);
  `ImportReport` accounts for every row as imported/updated/skipped/invalid/
  duplicated (never silently dropped).
- `services/admin/service.py` + `api/routes/admin.py`: platform-admin creates
  developers and adds members (promotes their role).
- `api/routes/developer.py`: developer-scoped projects/phases/units/payment-plans
  CRUD + `POST .../inventory/import`.
- `api/routes/catalog.py`: public `GET /developers/{id}`, `/projects/{id}`,
  `/projects/{id}/units`, `/units/{id}`.
- `schemas/`: `developer`, `project`, `unit`, `payment_plan`, `inventory`.
- 54 tests passing (22 new: inventory CRUD, verification stamping, ownership
  isolation, Excel preview/commit/reimport, money parsing).

## Phase 3 — done

- Migration `eaae6f607c77`: `search_vector tsvector` on `units` + `projects`,
  maintained by BEFORE INSERT/UPDATE triggers (`to_tsvector('simple', …)` is not
  IMMUTABLE so no GENERATED column), GIN indexes, existing-row backfill.
- `InventoryService`: populates PostGIS `projects.location` from lat/lng on
  create/update.
- `services/property/service.py` — `PropertySearchService.search_units`:
  structured filters (city/area/bedrooms[/min/max]/bathrooms/price/area/type/
  finishing/delivery/developer/project/status), `has_3d`, PostGIS `ST_DWithin`
  radius + `ST_Distance`, FTS via `websearch_to_tsquery` over unit+project
  vectors with `ts_rank` relevance, sort (relevance/price/area/delivery/newest/
  distance). Per-result `availability_label` (freshness, report §40).
- `schemas/search.py`; `api/routes/search.py` — `POST /api/v1/units/search`
  (full body) + `GET /api/v1/units` (query-param convenience).
- `tests/conftest.py`: autouse `clean_db` truncation → isolated DB tests.
- 64 tests passing (10 new: bedrooms/price/city/type filters, radius, FTS,
  has_3d, sort, combinations, availability label).

## Phase 4 — done

- `services/finance/service.py` — pure, deterministic, integer-piastres:
  * `calculate_payment_plan`: down payment (% or amount) + regular instalments
    (monthly / quarterly / semi-annual / annual) or a `custom` milestone
    schedule, optional balloon, separate maintenance. Schedule reconciles
    exactly to price; final instalment absorbs the rounding remainder; due
    dates advance from `start_date` with month-end clamping. FACT/ESTIMATE
    `notes`.
  * `calculate_affordability`: interest-free model — max unit price from
    monthly budget × term and available down payment, discounted for assumed
    maintenance; every assumption tagged, result marked ESTIMATE.
- `schemas/finance.py`; `api/routes/finance.py` — `POST /api/v1/finance/
  payment-plan`, `POST /api/v1/finance/affordability`.
- 80 tests passing (16 new: every frequency, remainder handling, balloon,
  maintenance separation, custom schedule, date advance, affordability binding
  cases, endpoint smoke + validation).

## Phase 5 — done

- `schemas/preferences.py`: `UserPreferences` (budget / down / monthly /
  locations / bedrooms / types / purpose / delivery / finishing / wants_3d) —
  shared by recommendations, conversation state, leads.
- `services/recommendation/service.py` — `RecommendationService`:
  * candidate set from explicit `unit_ids` OR a *permissive* search derived
    from preferences (budget ×1.3, bedrooms ±1; location left to scoring).
  * hard rules: only `available`; stale excluded per
    `INVENTORY_STALE_EXCLUDES_FROM_RECO`.
  * 7 weighted sub-scores (financial / location / unit / payment / delivery /
    developer / investment), weights from `RECO_WEIGHT_*` (normalised).
  * per-unit `score`, `confidence`, `reasons`, `matched`/`mismatched`,
    `breakdown`; investment note tagged ESTIMATE. LLM never sets the score.
- `repositories/unit_repository.get_many_full`.
- `schemas/recommendation.py`; `api/routes/recommendation.py` —
  `POST /api/v1/recommendations`.
- 86 tests passing (6 new: ranking + ordering, unavailable excluded, stale
  excluded, over-budget penalty, location weighting, explicit ids, wants_3d).

## Phase 6 — done

- Migration `8d431a225960`: `chunks.search_vector` (trigger-maintained) + GIN,
  GIN on `chunk_metadata` for metadata-filtered retrieval. up/down/up verified.
- `PGVectorProvider.search_by_vector` now returns `chunk_id` + `metadata`;
  `RetrievedDocument` gained those optional fields (legacy callers unaffected).
- `ingestion/documents/splitter.py` — `split_text` with real overlap, no
  trailing-empty chunk, per-chunk (unshared) metadata + `chunk_index`.
  Legacy `ProcessController` trailing-empty bug also fixed in place.
- `services/knowledge/retrieval.py` — `HybridRetriever`: embed → pgvector
  (score-thresholded via `RETRIEVAL_MIN_VECTOR_SCORE`) + Postgres FTS with
  metadata filters (`chunk_metadata->>…`) → **Reciprocal Rank Fusion** →
  materialise chunks + `Citation` (document title / source / project /
  developer / page / chunk_id).
- `services/knowledge/service.py` — `KnowledgeRetrievalService.retrieve` /
  `.answer` (answers only from context; `has_support=False` ⇒ no answer, no
  citations — spec §39) / `.index_chunk_rows` (embed + upsert into the kb's
  vector collection with document metadata). `from_app()` wires the lifespan
  clients.
- `schemas/knowledge.py`; `api/routes/knowledge.py` —
  `POST /api/v1/knowledge/{kb_id}/search` + `/answer` (auth required).
- Legacy `/api/v1/nlp/*` + `/api/v1/data/*` still mounted; `NLPController` is
  now superseded by the service (retire with the legacy routes).
- 100 tests passing (15 new: hybrid ranking, metadata filter, no-support
  refusal, grounded+cited answers, splitter behaviour).

## Phase 7 — done

- `services/investment/service.py` — deterministic `calculate_investment_metrics`
  (price/m² FACT; rental yield / ROI / 5-yr projection ESTIMATE/ASSUMPTION, all
  labelled), `InvestmentService.market_comparables` (from DB),
  `compare_investment_options`.
- `tools/` — typed wrappers over the Phase 2–6 services + `tools/registry.py`
  (`SPECS`, `call_tool`, `gemini_declarations()` for Phase 9). Agents call
  tools; tools call services; nothing reaches for globals.
- `services/leads/service.py` — `LeadService` (create/update + deterministic
  `score_lead`, viewing requests, developer routing, save-unit).
- `agents/extract.py` — rule-based AR+EN NL → `UserPreferences` (budget / down /
  monthly / bedrooms / locations / types / 3D / purpose / area).
- `agents/router/router.py` — AR+EN intent router → ordered agent list
  (property → investment → rag → lead; multi-agent turns supported).
- `agents/{property,investment,rag,lead}/agent.py` — node bodies.
- `graph/real_estate_graph.py` — LangGraph `StateGraph`:
  `extract → router → property → investment → rag → lead → respond`; each agent
  a no-op unless routed. `graph/respond.py` builds a grounded summary (LLM only
  rephrases, never adds facts).
- `services/conversation/service.py` — runs the graph, persists shared
  text/voice state on the `conversations` row (spec §34). Postgres checkpointer
  = later enhancement (state is persisted manually for now).
- `api/routes/chat.py` — `POST /api/v1/chat` (anonymous or authed).
  `api/dependencies/auth.py` gains `OptionalUser`.
- 118 tests passing (18 new: extraction AR/EN, routing cases from spec §44,
  end-to-end chat — search / property+investment / session persistence +
  viewing→lead / RAG no-info refusal).

## Phase 8 — done

- `storage/service.py` — `StorageService`: S3/MinIO via boto3 when credentials
  are set, else a local-filesystem backend (dev/tests, offline). `make_key`,
  put/get/exists/delete, presigned + public URLs.
- `ingestion/documents/extract.py` — PDF (PyMuPDF, per-page) + text/csv/md text
  extraction.
- `services/knowledge/ingest.py` — `DocumentIngestionService.ingest`: store raw
  bytes → `Document`(processing) + `Asset` + `DataChunk` rows (metadata: page /
  source / type / language / developer / project) → **commit** → embed +
  `index_chunk_rows` → `Document`(indexed). `.delete` removes chunks + the
  document's vector rows + the object.
- `repositories/knowledge_base_repository.py` — `KnowledgeBaseRepository.
  get_or_create/for_project`, `DocumentRepository`, `DataChunkRepository`.
- `services/inventory/visualization.py` — `VisualizationService`: validate
  format (glb/gltf) + size + `glTF` magic → object storage → upsert
  `unit_visualizations` row. **3D bytes never touch Postgres or RAG.** Also
  floor-plan / thumbnail / virtual-tour link setters, delete.
- `agents/rag/agent.py` — resolves a project's KB id at run time so chat RAG
  works once a doc is uploaded. `ConversationService._deps` builds the
  knowledge service whenever the app has the clients.
- Routes on `api/routes/developer.py`: `POST/GET/DELETE .../documents`,
  `POST .../units/{id}/visualization/model`, `PATCH .../visualization`,
  `DELETE .../visualization`. `schemas/document.py`, `schemas/visualization.py`.
- Tests (`tests/_fakes.py`, `api_kb` fixture): 129 passing (11 new — storage
  round-trip, ingest→indexed→retrievable, RAG-in-chat after upload, doc delete
  cascades vectors, GLB upload → `has_3d` + search filter + chat 3D preference,
  format/magic rejection, links + delete).

## Phase 9 — done (backend). See `docs/VOICE.md`.

- `voice/gemini_live.py` — isolates the `google-genai` surface:
  `mint_ephemeral_token` (single-use, short-TTL, model-scoped;
  `VoiceUnavailableError` 501/503 when the key/SDK can't) + `live_session_config`
  (model / voice / AUDIO modality / transcription / resumption / tools). Key
  stays server-side (spec §27).
- `services/voice/service.py` — `GeminiLiveService`: `create_session_token`,
  `execute_tool` (bridges to `tools.registry.call_tool` — **the same
  implementations text uses**), `append_transcript` (gated by
  `VOICE_STORE_TRANSCRIPTS`; no raw audio), `save_resumption_handle`. Operates
  on the shared `conversations` row (spec §25, §34).
- Voice system prompt: `stores/llm/templates/locales/{ar,en}/voice.py` —
  concise, consultative, never-invent / never-calculate rules.
- `api/routes/voice.py` — `GET /voice/config` (no key), `POST /voice/token`
  (auth required), `POST /voice/tool-call`, `POST /voice/transcript`,
  `POST /voice/resumption`.
- 139 tests passing (10 new: declarations shape, bilingual prompt, config leaks
  no key, token auth + 503-without-key + success-with-stub, tool-call runs the
  real tool layer, create_lead persists, transcript+resumption persist,
  voice↔text shared conversation state).
- **Live bidirectional audio** still needs a real `GEMINI_API_KEY` + a browser
  client (see `docs/VOICE.md`); everything else is covered offline.

## Phase 10 — done

- `LeadService`: `score_lead` (budget / down / monthly / requirements / locations
  / selected units / timeline [+ soon bonus] / viewing / contact), `update_lead`
  (status + notes), viewing developer-routing from unit **or** project.
- `repositories/lead_repository.py` — `LeadRepository` (for_user / for_developer,
  eager viewings), `ViewingRepository.for_developer`, `SavedUnitRepository`.
- `api/routes/leads.py` — `POST /leads`, `POST /viewings`, `GET /me/leads`,
  `POST|DELETE /units/{id}/save`, `GET /me/saved-units`.
- Developer inbox on `developer.py` — `GET /developer/{id}/leads` (status
  filter), `GET .../leads/{id}`, `PATCH .../leads/{id}`, `GET .../viewings`
  (all `current_developer_id`-scoped).
- 8 lead tests (scoring, user attach, viewing→routing→inbox, developer scoping,
  status update, save/unsave, auth + validation).

## Phase 11 — done

- `core/observability.py` — Prometheus domain metrics (`tool_calls_total`
  + latency, `agent_runs_total`, `chat_turns_total`, `rag_retrievals_total`,
  `recommendations_total`, `leads_created_total`, `viewings_requested_total`,
  `voice_tokens_minted_total`, `documents_ingested_total`); `observe_tool`
  wraps every `call_tool`. `configure_langsmith()` (opt-in via
  `LANGSMITH_TRACING` + key) called from lifespan.
- `core/middleware.py` — `RequestContextMiddleware`: request-id + method + path
  bound to structlog contextvars, completion logged with latency/status.
- `/metrics` moved off the obscure path; nginx restricts it to localhost;
  `prometheus.yml` updated.
- `.github/workflows/ci.yml` — builds the pgvector+PostGIS image, runs it,
  `ruff check`, `alembic upgrade head` + `alembic check` (drift gate), full
  `pytest`. The misnamed `.github/.workflows/` is removed.
- 4 observability tests.

**MVP backend complete** — 151 tests passing, ruff clean, migrations
reversible with zero drift. See `docs/DONE.md` for the definition-of-done
checklist.

## Security hardening pass — done (2026-08-29)

Worked `docs/SECURITY_SPEC.md` top to bottom. `docs/security.md` is the living
architecture document; the spec file stays as the requirements record with its
§111 checklist ticked against what landed.

**New `core` modules** — `ratelimit` (tiered, Redis-or-memory, plus the login
brute-force guard), `http_security` (security headers + a raw-ASGI body-size
limiter), `errors` (production error sanitisation), `audit` (audit trail +
security event log), `files` (magic-byte validation, filename and storage-key
safety), `urls` (stored-URL validation + SSRF gate), `ai_guardrails` (prompt
fencing + output policy), `csv_safe` (formula-injection escaping).

**New tables** (migration `1d7d561d6138`) — `audit_logs`, `revoked_tokens`,
`voice_sessions`; plus `documents.visibility` and the user columns for token
versioning, TOTP and password reset. Reversible, no drift.

**Behaviour changes worth knowing about**
- Cross-tenant reads now answer **404, not 403** (projects, leads, knowledge
  bases, conversations, voice sessions) — a 403 confirmed the id existed.
- `/voice/tool-call`, `/transcript`, `/resumption` require authentication and a
  session the caller actually minted. The mobile client already minted first;
  it now also calls the new `/voice/end` on hang-up to free its slot.
- `/knowledge/{kb_id}/*` is tenant-scoped; end users reach the same documents
  through `/chat`, where the retrieval scope limits them to public ones.
- `HybridRetriever.retrieve` takes a **required** `scope`.
- Hidden units are no longer reachable from any public read.
- Request bodies reject unknown fields (`StrictModel`); minimum password length
  is 12.
- `/healthz` returns `{"status": "ok"}` only; detail moved to
  `/internal/health` behind platform-admin auth.

**Tests** — 306 passing (was 158). Seven new suites under
`tests/test_security_*.py` covering §89–94: transport, authorization/IDOR/tenant
isolation, RAG leakage, AI tool authorization and prompt injection, file
uploads, SSRF/URL validation, and rate limits.

**Still open** (all in `security.md` §17): malware scanning, background workers
for ingestion, automated backups + restore rehearsal, cloud IAM least
privilege, and the `frontend.zip` history rewrite.

