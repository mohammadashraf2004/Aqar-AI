# Frontend

Two client apps for the AI real-estate SaaS. See `../docs/FRONTEND_ARCHITECTURE.md`.

```
frontend/
├── openapi.json   # backend contract — regenerate with `npm run gen:types` after API changes
├── shared/        # @re/shared — generated types, typed API client, endpoints, zod, tokens, i18n
├── mobile/        # Expo (React Native) — buyer app
└── portal/        # Next.js — developer portal
```

## Setup

Node 20+ / npm 10+.

```bash
cd frontend
npm install                 # installs all workspaces
npm run gen:types           # regenerate shared/src/api-types.ts from openapi.json
npm run typecheck           # tsc --noEmit across workspaces
npm run lint
```

### Mobile
```bash
cd mobile
cp .env.example .env        # set EXPO_PUBLIC_API_URL
npx expo start
```

### Portal
```bash
cd portal
cp .env.example .env.local  # set NEXT_PUBLIC_API_URL
npm run dev
```

## Rules

- Types come from `openapi.json`. Never hand-write response shapes. No `any`.
- No secrets in the client. Only `EXPO_PUBLIC_API_URL` / `NEXT_PUBLIC_API_URL`.
- The backend owns all business decisions; the frontend only renders them.
- Demo fixtures live in `*/fixtures/` and are labelled `DEMO` in the UI.
