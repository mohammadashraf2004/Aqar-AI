# MVP definition of done (spec §49)

Backend status against the spec's checklist. `✅` = built + tested; `🟡` = backend
done, needs a frontend and/or a live API key to exercise end-to-end.

| # | Item | Status | Where |
|---|---|---|---|
| 1 | User can chat in Arabic/English | ✅ | `POST /api/v1/chat`, `agents/extract.py`, `agents/router/` |
| 2 | User can talk using real-time Gemini voice | 🟡 | `api/routes/voice.py`, `services/voice/`, `voice/gemini_live.py` — needs `GEMINI_API_KEY` + browser (`docs/VOICE.md`) |
| 3 | Voice and text share the same user/conversation state | ✅ | both use the `conversations` row + `tools/registry`; `test_voice.py::test_voice_and_text_share_conversation_state` |
| 4 | Developer can add projects | ✅ | `POST /developer/{id}/projects` |
| 5 | Developer can add units | ✅ | `POST /developer/{id}/projects/{pid}/units` |
| 6 | Developer can upload Excel/CSV inventory | ✅ | `POST .../inventory/import` (`InventoryImporter`) |
| 7 | Inventory is validated | ✅ | per-row validate → imported/updated/skipped/invalid/duplicated; nothing silently dropped |
| 8 | Inventory has freshness/verification info | ✅ | `last/price/availability_verified_at` + `verification_source`; `is_fresh` / `availability_label` |
| 9 | User can search naturally | ✅ | `agents/extract.py` → `search_units`; `test_chat.py` |
| 10 | PostgreSQL handles structured property search | ✅ | `PropertySearchService` |
| 11 | PostGIS handles location queries | ✅ | `ST_DWithin` radius + `ST_Distance`; `test_search.py::test_radius_search...` |
| 12 | FTS handles keyword retrieval | ✅ | `search_vector` triggers on `units`/`projects`/`chunks`; `websearch_to_tsquery` |
| 13 | pgvector handles semantic retrieval | ✅ | `PGVectorProvider` + `HybridRetriever` |
| 14 | Existing RAG works with project documents | ✅ | `DocumentIngestionService` → `KnowledgeRetrievalService`; `test_documents.py` |
| 15 | LangGraph routes between agents | ✅ | `graph/real_estate_graph.py`; `test_router.py` |
| 16 | Property Agent searches real inventory | ✅ | `agents/property/agent.py` |
| 17 | RAG Agent answers documentation questions | ✅ | `agents/rag/agent.py`; grounded + cited |
| 18 | Investment Agent handles investment analysis | ✅ | `agents/investment/agent.py`, `services/investment/` (ESTIMATE-tagged) |
| 19 | Finance calculations are deterministic | ✅ | `services/finance/service.py`; 16 tests |
| 20 | Recommendation engine ranks units | ✅ | `services/recommendation/service.py`; weighted, configurable |
| 21 | Unavailable units cannot be recommended | ✅ | hard filter in `RecommendationService`; `test_recommendation.py` |
| 22 | Stale inventory is handled safely | ✅ | `INVENTORY_STALE_EXCLUDES_FROM_RECO`; `availability_label` never over-claims |
| 23 | User can filter/request units with 3D | ✅ | `has_3d` filter + `"عايز 3D"` → `wants_3d`; `test_visualization.py` |
| 24 | Developer can upload 3D models | ✅ | `POST .../units/{id}/visualization/model` (glb/gltf, magic-checked) |
| 25 | Frontend can display GLB/GLTF | 🟡 | backend serves `model_url`; `Unit3DViewer` is a frontend task |
| 26 | User can view floor plans | ✅ | `floor_plan_url` on `unit_visualizations` |
| 27 | User can request a viewing | ✅ | `POST /api/v1/viewings`; `test_leads.py` |
| 28 | Leads are stored and routed | ✅ | `LeadService`; routed to `developer_id`; developer inbox |
| 29 | AI never invents prices/availability/payment plans | ✅ | tools are the only factual source; `has_support=False` ⇒ no answer; finance/reco are deterministic services |
| 30 | Source info preserved for RAG | ✅ | `Citation` (doc title / source / project / developer / page / chunk_id) |
| 31 | Voice uses secure ephemeral Gemini auth | ✅ | `mint_ephemeral_token`; `/voice/token` requires auth |
| 32 | Gemini API key never exposed to frontend | ✅ | `SecretStr`; `test_voice.py::test_config_never_leaks_key` + token-response scan |
| 33 | Voice interruptions work | 🟡 | frontend responsibility (`docs/VOICE.md` §4) |
| 34 | Voice reconnection / session resumption | 🟡 | `session_resumption` in config + `POST /voice/resumption`; reconnect is frontend |
| 35 | Tests cover core business logic | ✅ | 306 tests: finance, recommendation, search, RAG, routing, leads, ingestion, voice bridge, and seven security suites |
| 36 | Logging / observability implemented | ✅ | structlog + request middleware + Prometheus domain metrics + optional LangSmith |
| 37 | Security spec implemented (application layer) | ✅ | `docs/security.md`; `SECURITY_SPEC.md` §111 checklist; `tests/test_security_*.py` |

## Not in scope of this repo

The **frontend** (chat UI, voice UI with mic capture / PCM streaming / barge-in,
`Unit3DViewer`, property result cards) — the backend exposes stable contracts for
all of it. See `docs/VOICE.md` for the voice client contract.

## To run the full stack

`docs/PROGRESS.md` → Phase 0 section, and `README.md` → *Local development*.
Live LLM / voice need real keys in `src/.env`
(`OPENAI_API_KEY`, `COHERE_API_KEY`, `GEMINI_API_KEY`).
