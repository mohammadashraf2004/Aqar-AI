# Frontend progress

Phases map to `../docs/FRONTEND_ARCHITECTURE.md` §5 / the mobile+portal spec §83.

| Phase | Scope | Status |
|---|---|---|
| 1 | Repo inspection + architecture report + backend gap closure | ✅ |
| 2 | `@re/shared` (types, client, endpoints, tokens, i18n) + design system + both skeletons | ✅ |
| 3 | Auth — mobile secure-store + refresh; portal login + role guard | ✅ |
| 4 | Mobile: tabs, Home, Explore + filters, Property details + gallery | ✅ |
| 5 | Portal: shell + Dashboard, Projects CRUD, Units CRUD | ✅ |
| 6 | Portal: inventory import wizard (upload → preview → confirm) | ✅ |
| 7 | Mobile: AI text chat (structured cards, follow-ups, AR detection) | ✅ |
| 8 | Mobile: recommendation reasons, save, viewing form, lead flow | ✅ (in chat + details) |
| 9 | `Unit3DViewer` (GLB/GLTF), floor-plan / virtual-tour viewers | 🟡 buttons + `has_3d` gating wired; three.js viewer component pending |
| 10 | Portal: 3D + image + document upload with status/progress | 🟡 endpoints in `@re/shared`; upload UI pending |
| 11 | Mobile: voice screen (states, transcript, interruption, resume) | 🟡 state machine + ephemeral-token flow scaffolded; Gemini Live audio pipeline pending |
| 12 | Portal leads inbox + detail + status; mobile viewings history; analytics | ✅ |
| 13 | Tests (RTL / Vitest / Playwright) | ⬜ |
| 14 | Performance + security polish | ⬜ |

## Verification per commit

`tsc --noEmit` + `eslint` clean across `shared`, `mobile`, `portal`.
Types are generated from `openapi.json` — run `npm run gen:types` after any
backend schema change.

## Done — mobile (`mobile/`)

Expo Router + TS strict + NativeWind. `lib/` (env, secure-store auth + refresh,
`@re/shared` client, TanStack query client, shared conversation id, typed
`/chat` result extractors). `i18n/` (i18next en/ar + RTL). `components/`
(ui primitives, `PropertyCard`/`MatchScore`/`AvailabilityBadge`/`PriceDisplay`,
`PaymentPlanCard` — backend values only, error/empty/skeleton states).
Screens: Home (AI CTA + popular + recommended), AI chat (structured property
cards, follow-ups, Arabic detection), Explore (chip filters → `/units/search`),
Property details (gallery + payment plans + 3D/floor-plan/tour gating +
save + request-viewing), Saved, Profile (prefs + viewings + leads + language),
Onboarding (3-step → `PATCH /me/preferences`), Voice (state machine + token
flow), sign-in, +not-found.

## Done — portal (`portal/`)

Next.js App Router + TS strict + Tailwind. `lib/` (`@re/shared` client with
localStorage tokens + refresh, `developerIdFor`, session provider + query
provider). `components/ui` (Card, Button, Input, Select, Badge, DataTable,
StatCard, Error/Empty/Skeleton). Auth: `/login` + `(dash)` layout with role
guard + sidebar. Pages: Dashboard (analytics stat cards + inventory health +
recent leads), Projects (list + create), Project detail (info + unit table +
add unit), Units (project picker), Inventory import wizard (preview report with
per-row actions → confirm), Leads (filterable inbox), Lead detail (requirements
+ viewings + status/notes update).

## Remaining

- `Unit3DViewer` (expo-gl/three for mobile, @react-three/fiber for portal preview).
- Portal upload UIs for 3D models / images / documents (endpoints ready).
- Gemini Live audio pipeline in `mobile/app/voice.tsx` (`startSession()` hook point;
  see `../docs/VOICE.md`).
- Test suites; perf/security pass.
- Demo fixtures under `*/fixtures/` labelled `DEMO`.
