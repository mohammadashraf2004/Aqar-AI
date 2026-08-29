# Frontend Architecture Report

**Scope:** two client apps for the AI real-estate SaaS — a buyer **mobile app**
and a **developer web portal** — talking to the existing FastAPI backend.
**Status:** Phase 1 (this report) + backend integration gaps closed.

---

## 1. Repository inspection

| Area | Finding |
|---|---|
| Existing frontend | **None.** Greenfield. |
| Backend | FastAPI, 87 operations under `/api/v1`, OpenAPI at `/openapi.json` (checked in as `frontend/openapi.json`). |
| Auth | JWT. `POST /auth/login` (OAuth2 form, `username`=email) **or** `POST /auth/login/json`; `POST /auth/refresh`; `GET /auth/me`. Access + refresh tokens; access carries `role`. Roles: `user`, `developer_admin`, `developer_sales`, `platform_admin`. Developer routes are scoped by `developer_id` in the path + membership. |
| Chat | `POST /api/v1/chat` — **not streaming**, returns a fully structured `ChatResponse` (`route`, `preferences`, `property_result.recommendation.recommendations[]`, `knowledge_result`, `citations`, `lead_result`). Frontend renders cards from structured data — no LLM-text parsing needed (spec §63). |
| Voice | `GET /voice/config` (no key), `POST /voice/token` (auth → ephemeral token + Live `config`), `POST /voice/tool-call` (executes a Gemini function call server-side), `POST /voice/transcript`, `POST /voice/resumption`. Client-to-server; key never leaves backend. |
| RAG | Public via `/chat`'s RAG agent; direct `POST /knowledge/{kb_id}/search|answer` (auth). |
| 3D / storage | `POST /developer/{id}/projects/{pid}/units/{uid}/visualization/model` (multipart glb/gltf), `PATCH .../visualization` (floor-plan / tour URLs), `DELETE`. `UnitOut.visualization` exposes `has_3d`, `model_url`, `floor_plan_url`, `virtual_tour_url`, `visualization_status`. |
| Images | **Added this phase**: `images` jsonb on projects/units, `POST/DELETE .../images`, `image_urls[]` on `ProjectOut`/`UnitOut`, `GET /_local-storage/{key}` dev serve. |
| CORS | **Added this phase**: `CORSMiddleware` from `CORS_ORIGINS`. |
| Analytics / profile | **Added this phase**: `GET /developer/{id}/analytics`, `GET|PUT|PATCH /me/preferences`, `GET /me/viewings`. |
| Env | Backend `src/.env` (`docs/PROGRESS.md`). Frontend gets only a public API URL. |
| Docker | `docker/docker-compose.yml` (api, nginx, postgres, minio, redis, prometheus, grafana). |

### Backend edits made (integration surface only — no business logic moved)

`CORSMiddleware`; `images` column + `MediaService` + image routes + `image_urls`
computed field + local-storage serve route; `developer_analytics`; `/me/preferences`
+ `/me/viewings`. All covered by `tests/test_frontend_contract.py`. Nothing in
the AI / finance / recommendation / lead logic changed.

### Gaps deferred (frontend works without them; documented for later)

- **Streaming chat** — `/chat` is a single response. UI shows a typing indicator
  then renders. A future `/chat/stream` (SSE) can be added without UI rework.
- **Signed upload URLs** — 3D/images upload multipart through the API. Fine for
  MVP + MinIO; swap to presigned PUT for large models in prod.
- **Saved projects** — only saved units exist (spec §25 permits this).
- **Push notifications** — architecture prepared (`§66`), no backend delivery yet.
- **`GET /me/leads/{id}`** — list only; profile shows the list.

---

## 2. Applications & stack

```
frontend/
├── openapi.json            # source of truth for types (regenerate on API change)
├── shared/                 # framework-agnostic: generated types, api client, zod, tokens, i18n keys
├── mobile/                 # Expo (React Native) + Expo Router + TS   — the BUYER app
└── portal/                 # Next.js App Router + TS                  — the DEVELOPER portal
```

| | Mobile | Portal |
|---|---|---|
| Framework | Expo SDK 51+, Expo Router, React Native, TypeScript (strict) | Next.js 14 App Router, React, TypeScript (strict) |
| Server state | TanStack Query | TanStack Query |
| Client state | Zustand (filters, chat UI, voice UI only) | Zustand (table filters, wizard state) |
| Forms | React Hook Form + Zod | React Hook Form + Zod |
| Styling | NativeWind (Tailwind) + a token module | Tailwind + shadcn-style primitives + tokens |
| Data fetching | `shared/api` typed client (fetch) | same |
| i18n / RTL | `i18next` + `expo-localization`; `I18nManager` RTL | `next-intl`; `dir="rtl"` |
| 3D | `expo-gl` + `three` / `expo-three` (`Unit3DViewer`) | `@react-three/fiber` + `drei` |
| Voice | `expo-av` / `expo-audio` mic capture + `@google/genai` Live (ephemeral token) | n/a |
| Auth storage | `expo-secure-store` | httpOnly cookie via a Next route handler, or `localStorage` for MVP |
| Tests | Jest + `@testing-library/react-native` | Vitest + Testing Library + Playwright (smoke) |
| Typecheck / lint | `tsc --noEmit`, ESLint (typescript-eslint, no `any`) | same |

Shared design tokens live in `shared/tokens.ts` (colours, spacing, radius,
typography scale, shadows) and are consumed by both Tailwind configs.

---

## 3. API contract → screen map

| Screen / feature | Endpoint(s) |
|---|---|
| **Mobile — onboarding** | `PATCH /me/preferences` |
| Home | `POST /chat` (or `GET /units?sort=...` for "recommended"), `GET /me/preferences` |
| AI chat | `POST /chat` `{message, session_id?, language?}` → `ChatResponse` |
| Voice | `GET /voice/config` → `POST /voice/token` → Gemini Live → `POST /voice/tool-call` per function call → `POST /voice/transcript` / `/voice/resumption` |
| Explore + search | `POST /units/search` (rich body) / `GET /units` (query params) → `UnitSearchResponse` |
| Property details | `GET /units/{id}` → `UnitOut` (incl. `payment_plans`, `visualization`, `image_urls`), `GET /projects/{id}` |
| Payment plan | values already on `UnitOut.payment_plans`; recompute with `POST /finance/payment-plan` |
| Affordability | `POST /finance/affordability` |
| Recommendations | `POST /recommendations` `{preferences, unit_ids?}` → `RecommendationResponse` (score, reasons, matched/mismatched) |
| Investment panel | `POST /voice/tool-call {name:"calculate_investment_metrics"}` **or** a direct route (uses the same tool) |
| Compare | `GET /units/{id}` ×N (client-side table); `POST /voice/tool-call {name:"compare_units"}` optional |
| Save / unsave | `POST` / `DELETE /units/{id}/save`; list via `GET /me/saved-units` |
| Request viewing | `POST /viewings` `{unit_id?, project_id?, preferred_slots, contact_*}` |
| Profile | `GET /auth/me`, `GET /me/preferences`, `GET /me/leads`, `GET /me/viewings`, `GET /me/saved-units` |
| **Portal — login** | `POST /auth/login/json` → tokens; `GET /auth/me` → role + `memberships[].developer_id` |
| Dashboard | `GET /developer/{id}/analytics` |
| Projects list / detail | `GET|POST /developer/{id}/projects`, `PATCH .../projects/{pid}`, `GET /projects/{pid}` |
| Units | `GET|POST /developer/{id}/projects/{pid}/units`, `PATCH|DELETE .../units/{uid}` |
| Payment plans | `POST /developer/{id}/projects/{pid}/payment-plans` |
| Inventory import wizard | `POST .../inventory/import?dry_run=true` → preview `ImportReport`; `?dry_run=false` → apply |
| Documents | `GET|POST|DELETE /developer/{id}/projects/{pid}/documents` (`DocumentOut.status`) |
| 3D assets | `POST .../units/{uid}/visualization/model`, `PATCH .../visualization`, `DELETE` |
| Project / unit images | `POST|DELETE /developer/{id}/projects/{pid}[/units/{uid}]/images` |
| Leads inbox / detail | `GET /developer/{id}/leads` (`?status=`), `GET .../leads/{lid}`, `PATCH .../leads/{lid}` |
| Viewings | `GET /developer/{id}/viewings` |
| Analytics | `GET /developer/{id}/analytics` |
| Team | `GET /developer/{id}/members`; admin-only: `PATCH|DELETE .../members/{mid}`, `GET|POST /developer/{id}/invitations`, `POST .../invitations/{iid}/reissue`, `DELETE .../invitations/{iid}` |
| Accept invitation (public) | `POST /invitations/preview`, `POST /invitations/accept` → `TokenPair` |
| Settings | `GET /developers/{id}`, `POST /admin/developers/{id}/members` (platform admin) |

### Error contract (both apps)

`401` → refresh once, else sign out. `403` → "You don't have access." `404` →
empty/gone state. `422` → field errors from `detail[]`. `429` → "Too many
requests, try again shortly." `5xx` / network → "Something went wrong."
Never surface raw messages (spec §32). Availability wording from
`UnitOut` verification fields + `UnitSearchItem.availability_label`.

---

## 4. Frontend rules (from the spec)

- The backend decides availability, affordability, scores, verification, lead
  qualification. The frontend **only renders** those decisions (§75).
- No hard-coded inventory. Demo fixtures live in `*/fixtures/` and are labelled
  `DEMO` in the UI (§81).
- No secrets in the client. `EXPO_PUBLIC_API_URL` / `NEXT_PUBLIC_API_URL` only.
  Gemini key never present; voice uses the ephemeral token from `/voice/token`
  (§10, §68, §84).
- Types are generated from `openapi.json` — no hand-written response types, no
  `any` (§67).

---

## 5. Build order (spec §83)

| Phase | Deliverable |
|---|---|
| 1 | *This report* + backend gap closure ✅ |
| 2 | `shared/` (generated types, typed client, zod, tokens, i18n); both app skeletons; design system |
| 3 | Auth (mobile secure-store + refresh; portal login + role guard) |
| 4 | Mobile: tab nav, Home, Explore + filters, Property details, gallery |
| 5 | Portal: shell + Dashboard, Projects CRUD, Units CRUD |
| 6 | Portal: inventory import wizard (upload → map → validate → preview → confirm) |
| 7 | Mobile: AI text chat (structured cards, follow-ups, AR/EN + RTL) |
| 8 | Mobile: recommendation UI (match %, reasons), compare, save, viewing form, lead flow |
| 9 | `Unit3DViewer` (GLB/GLTF, lazy), floor-plan + virtual-tour viewers |
| 10 | Portal: 3D + image + document upload with status/progress |
| 11 | Mobile: voice screen (states, transcript, interruption, resume) + voice↔visual results |
| 12 | Portal: leads inbox + detail + status; mobile viewings history; analytics |
| 13 | Tests (unit + RTL + Playwright smoke) |
| 14 | Performance (image/query/3D lazy-load, caching) + security pass |

After every phase: `tsc --noEmit`, ESLint, fix, verify against the running API.
