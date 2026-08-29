# AI Real-Estate SaaS (MVP)

Egyptian AI-powered real-estate customer-service & recommendation platform — text
and real-time voice. Migrated from the `mini-rag` tutorial (see `LICENSE` and the
git baseline commit); the original course README is preserved in git history.

## Where things are

| Doc | Purpose |
|---|---|
| `docs/PROGRESS.md` | Phase-by-phase status — **start here** |
| `docs/DEV_ENVIRONMENT.md` | Full machine runbook — dependency pins, WSL/Windows boundaries, EAS builds |
| `docs/ARCHITECTURE_MIGRATION_REPORT.md` | Phase 0 analysis of the original code + full migration plan |
| `docs/DECISIONS.md` | Locked architecture decisions (D1–D12) |
| `docs/VOICE.md` | Gemini Live voice contract |
| `docs/SECURITY_SPEC.md` | Security requirements the code is written against |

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

## Launching the project

Three services make up the app. Start them in this order — the portal and the
mobile app are both useless without the backend, and the backend will not boot
without Postgres.

```
   Postgres  ──▶  FastAPI :5000  ──┬──▶  Developer portal :3001   (Next.js, web)
   (docker)                        └──▶  Metro :8081              (Expo, mobile)
```

### 0. Prerequisites

- **Docker** (Docker Desktop on Windows) — for Postgres.
- **Python 3.10** + conda — for the backend.
- **Node ≥ 20** (22 recommended) — for the portal and the mobile app.
- **On Windows: run all Node tooling from WSL, never `cmd.exe`.** Windows
  `npm install` fails on this repo — `@google/genai`'s preinstall script and
  react-native's very deep paths trigger `EPERM` — and leaves a half-written
  `node_modules` with mismatched native binaries. See `docs/DEV_ENVIRONMENT.md` §1.

### 1. First-time setup (once per clone)

```bash
# ── Python environment ───────────────────────────────────────────
conda create -n realestate-mvp python=3.10 -c conda-forge
conda activate realestate-mvp
pip install -r requirements-dev.txt

# ── Infrastructure (Postgres w/ pgvector + PostGIS, MinIO, Redis) ─
cd docker
cp env/.env.example.postgres env/.env.postgres
cp env/.env.example.app      env/.env.app
cp env/.env.example.grafana  env/.env.grafana
docker compose up -d postgres redis minio minio-setup

# ── Backend config ───────────────────────────────────────────────
cd ../src
cp .env.example .env
#   Set POSTGRES_PORT to match the container you started (see Ports below).
#   Optional: OPENAI_API_KEY / COHERE_API_KEY / GEMINI_API_KEY — without them
#   the server boots fine and the AI endpoints return 501/503 by design.

# ── Schema + demo data ───────────────────────────────────────────
alembic upgrade head
python -m scripts.seed                  # admin@example.com / admin12345
python -m scripts.seed_demo_inventory   # 4 projects / 16 units (--purge to undo)

# ── Frontend workspace ───────────────────────────────────────────
cd ../frontend
npm install --legacy-peer-deps          # from WSL. --legacy-peer-deps is required:
                                        # Expo's peer graph doesn't satisfy npm's
                                        # strict resolver.
cp portal/.env.example portal/.env.local
printf 'EXPO_PUBLIC_API_URL=http://localhost:5000\nEXPO_PUBLIC_API_VERSION=v1\n' > mobile/.env
```

### 2. Run it (every session, including after a reboot)

Four terminals. **Docker Desktop must be running first.**

```bash
# ── 1. Database ──────────────────────────────────────────────────
docker start re-dev-db        # or: cd docker && docker compose up -d postgres
```

```bash
# ── 2. Backend ───────────────────────────────────────────────────
cd src
conda activate realestate-mvp
uvicorn main:app --host 0.0.0.0 --port 5000 --reload
```

Wait for `Application startup complete.`, then open <http://localhost:5000/docs>.
`--host 0.0.0.0` (not `127.0.0.1`) is what lets a phone or emulator reach the API.

```bash
# ── 3. Developer portal ──────────────────────────────────────────
cd frontend/portal
npm run dev                   # → http://localhost:3001
```

```bash
# ── 4. Mobile app ────────────────────────────────────────────────
cd frontend/mobile
npx expo start -c             # → http://localhost:8081, then press:
                              #   w  open in a web browser
                              #   a  Android emulator
                              #   i  iOS simulator (macOS only)
                              #   or scan the QR code with Expo Go
```

`-c` clears the Metro cache. Use it after a reboot, after a dependency change,
or any time an edit doesn't hot-reload — on WSL a **stale bundle is the default
failure**, because WSL receives no file-change events for `/mnt/d`. The first
bundle after `-c` takes 2–4 minutes; every one after that takes seconds.

### 3. Ports

Everything binds loopback except nginx, so nothing is exposed to your network
unless you publish it deliberately (security spec §51, §63).

| Port | Service | Started by |
|---|---|---|
| **5000** | FastAPI backend — `/docs`, `/api/v1/…` | `uvicorn` |
| **3001** | Next.js developer portal | `npm run dev` in `frontend/portal` |
| **8081** | Metro / Expo dev server (`/status`) | `npx expo start` in `frontend/mobile` |
| **5432** | Postgres — `docker compose` service | `docker compose up -d postgres` |
| **5544** | Postgres — standalone `re-dev-db` container | `docker start re-dev-db` |
| 9000 / 9001 | MinIO — S3 API / web console | `docker compose up -d minio` |
| 6379 | Redis — cache, sessions, rate limits | `docker compose up -d redis` |
| 9090 | Prometheus | `docker compose up -d prometheus` |
| 3000 | Grafana | `docker compose up -d grafana` |
| 80 | nginx — the only public ingress, full-stack profile | `docker compose up -d nginx` |

**Pick one Postgres and make `src/.env` agree with it.** The compose service
publishes **5432**; the standalone `re-dev-db` dev container publishes **5544**.
`.env.example` ships `5432`, so if you use `re-dev-db` set `POSTGRES_PORT=5544`.

Ports 3000 and 5432 are commonly already taken by other projects' containers —
run `docker ps` before blaming this stack.

Where each address is configured:

| Setting | File | Default |
|---|---|---|
| `NEXT_PUBLIC_API_URL` | `frontend/portal/.env.local` | `http://localhost:5000` |
| `EXPO_PUBLIC_API_URL` | `frontend/mobile/.env` | `http://localhost:5000` |
| `POSTGRES_HOST` / `POSTGRES_PORT` | `src/.env` | `localhost` / `5432` |
| `S3_ENDPOINT_URL` | `src/.env` | `http://localhost:9000` |

Voice runs **client-to-server**: the app holds the Gemini Live WebSocket
directly and the backend only mints ephemeral tokens at `/api/v1/voice/token`.
There is no local WebSocket server to start. See `docs/VOICE.md`.

### 4. Running on a device

`localhost` means something different inside an emulator or on a phone, so the
mobile app needs one of these.

**Android emulator** — map the emulator's `localhost` back to the host. This is
wiped every time the emulator restarts:

```bash
adb reverse tcp:8081 tcp:8081    # Metro
adb reverse tcp:5000 tcp:5000    # backend API
```

With those in place `EXPO_PUBLIC_API_URL=http://localhost:5000` works as-is.
Without them you would need `http://10.0.2.2:5000`.

**Physical phone (Expo Go)** — the phone reaches your machine over Wi-Fi, so
point it at your **LAN IP**, never `localhost`:

```
exp://<your-lan-ip>:8081        # Expo Go
http://<your-lan-ip>:5000       # the API → put this in mobile/.env
```

The SDK in `mobile/package.json` must match the Expo Go build installed on the
phone. The App Store ships exactly one Expo Go supporting exactly one SDK, which
is why this project targets **SDK 54** rather than the latest.

> **On Windows + WSL this needs a port-forward.** Metro binds the WSL NAT
> address, which nothing on your Wi-Fi can reach — and `expo start --lan` prints
> *that* unreachable address. A `netsh interface portproxy` entry bridges
> Windows' LAN IP to it, and it goes stale on every `wsl --shutdown` or reboot;
> the symptom is the phone hanging forever on "Downloading JavaScript bundle".
> The refresh command and the firewall rules it depends on are in
> `docs/DEV_ENVIRONMENT.md` §10.

### 5. When something is wrong

| Symptom | Cause | Fix |
|---|---|---|
| Backend won't start, DB connection refused | Postgres container is down, or `POSTGRES_PORT` doesn't match it | `docker ps`, then `docker start re-dev-db`; check the port in `src/.env` |
| Edits don't hot-reload (Metro or Next) | WSL gets no inotify events for `/mnt/d` | Restart the dev server: `npx expo start -c`, or `rm -rf .next && npm run dev` |
| App has no data, or a stray `Shared State Proj` appears | **`pytest` resets the dev database** — the `db`-marked tests drop tables on the same DB the apps use | Re-run `python -m scripts.seed` and `python -m scripts.seed_demo_inventory` |
| Phone stuck on "Downloading JavaScript bundle" | Stale WSL port-forward after a reboot | `docs/DEV_ENVIRONMENT.md` §10 |
| `localhost:3001` refused from the browser but works inside WSL | WSL2's localhost relay is flaky per-port | Use the WSL IP (`hostname -I`), or `wsl --shutdown` to reset the relay |
| AI / chat / voice endpoints return 501 or 503 | No `OPENAI_API_KEY` / `COHERE_API_KEY` / `GEMINI_API_KEY` | Add real keys to `src/.env`. This is by design, not a bug |
| Type errors or missing modules everywhere after install | Windows `npm install`, or a stale nested copy npm kept | Reinstall from WSL; see `docs/DEV_ENVIRONMENT.md` §4 and §9 |

`docs/DEV_ENVIRONMENT.md` is the full runbook — every dependency pin and what it
prevents, the WSL/Windows boundaries, EAS builds, and the React 19 migration
notes. Read it before changing tooling.

## Tests

```bash
pytest                 # from repo root; DB tests skip if no database is reachable
pytest -m unit         # fast, no infra
ruff check src tests

cd frontend
npm run typecheck      # tsc across shared + portal + mobile
npm run lint           # eslint --max-warnings 0
npm test               # shared + portal + mobile
```

> `pytest` runs the `db`-marked tests against your **dev** database and drops its
> tables. Re-seed afterwards — see the troubleshooting table above.

## Status

**MVP backend complete** — all 11 phases (`docs/PROGRESS.md`), **151 tests
passing**, ruff clean, migrations reversible with zero ORM drift. Definition-of-
done checklist in `docs/DONE.md`; voice client contract in `docs/VOICE.md`.

The legacy RAG endpoints (`/api/v1/nlp/*`, `/api/v1/data/*`) are still mounted
and now run on the migrated schema; retire them once the frontend no longer
calls them.
