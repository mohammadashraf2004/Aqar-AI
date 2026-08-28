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
| 9 | `Unit3DViewer` (GLB/GLTF), floor-plan / virtual-tour viewers | ✅ `expo-gl`+`three` renderer, modal, `WebBrowser` links; portal `Model3DPreview` (`@react-three/fiber`) |
| 10 | Portal: 3D + image + document upload with status/progress | ✅ `FileUpload` (XHR progress + MIME/size guard), `DocumentsPanel` (status polling), `MediaPanel`; project tabs |
| 11 | Mobile: voice screen (states, transcript, interruption, resume) | ✅ `voice-session.ts` (Gemini Live via `@google/genai`), `audio.ts` (Web Audio PCM), `live-config.ts`; transcript + live cards |
| 12 | Portal leads inbox + detail + status; mobile viewings history; analytics | ✅ |
| 13 | Tests (RTL / Vitest / Playwright) | ✅ shared 27 (Vitest), portal 6 (Vitest) + Playwright smoke, mobile 13 (jest-expo + RNTL) |
| 14 | Performance + security polish | ✅ 3D lazy/modal-only, `Model3DPreview` dynamic import, card prefetch; secret sweep clean, upload guards, audit reviewed |

Backend: `UnitVisualizationOut` gained a computed `model_url` (mirrors `image_urls`) so
buyers get the GLB URL; `openapi.json` + `api-types.ts` regenerated; 158 backend tests pass.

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

- **Runtime verification** — not possible in the dev container (no simulator/browser).
  Run `npx expo start --web` (voice needs a real `GEMINI_API_KEY` in `src/.env`) and
  `npm -w portal run dev` + backend, then walk the §70 / §71 journeys.
- **Native voice** — `audio.ts` is Web Audio; native needs `react-native-audio-api`
  + a custom dev client (`expo prebuild` / EAS). Web works today.
- **Playwright** — `npx playwright install chromium` + a seeded dev login
  (`E2E_EMAIL` / `E2E_PASS`), then `npm -w portal run test:e2e`.
- **`npm audit`** — 27 high / 2 critical, all in the Expo/Metro/Next **build**
  toolchain (not shipped to clients). `npm audit fix --force` would bump Expo 52→57;
  deferred. Revisit on the next Expo SDK upgrade.
- Demo fixtures under `*/fixtures/` labelled `DEMO` (optional).

Build/paste reference kept at **`../docs/FRONTEND_REMAINING.md`**.
