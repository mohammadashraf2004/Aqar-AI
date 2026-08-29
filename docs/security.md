# Security architecture

> Living document. It describes what the code **actually does today**, not what
> is planned — planned work is tracked in `SECURITY_SPEC.md` §111. Section
> numbers in parentheses refer to that spec. Update this file in the same
> change that alters behaviour.
>
> Last reviewed: 2026-08-28.

---

## 1. Governing principles

Six sentences that decide every argument below (§112):

- **The AI is never a security boundary.** A model can be talked into anything;
  it can therefore be trusted to choose *what to do*, never *what is allowed*.
- **The frontend is never a security boundary.** Mobile and portal are
  convenience layers over an API that assumes they are hostile.
- **The database is never publicly reachable.**
- **A developer never supplies their own authorization scope.** They propose a
  `developer_id`; the backend decides whether it is theirs.
- **The LLM never enforces permissions.**
- **The user never supplies a trusted id or parameter.**

Defence is layered. Every control below has at least one other control behind
it, and no single failure is expected to be catastrophic on its own.

---

## 2. Threat model

| Class | Threats | Primary control | Backstop |
|---|---|---|---|
| **Authentication** | credential stuffing, brute force, password spraying, session/token theft, account takeover | argon2id + per-identifier/per-IP progressive throttle (`core/ratelimit.py`) | short access-token TTL, jti revocation, `token_version`, TOTP |
| **Authorization** | IDOR, horizontal + vertical escalation, cross-developer access | `api/dependencies/auth.py` dependencies resolve tenancy from the token | service-layer ownership re-check; 404 (not 403) on cross-tenant reads |
| **API** | injection, parameter tampering, mass assignment, replay, abuse | Pydantic `StrictModel` (`extra="forbid"`), explicit update schemas | SQLAlchemy parameterised queries; tiered rate limits |
| **Files** | malicious documents/images/3D, oversized uploads, decompression bombs, path traversal, hostile filenames | `core/files.py` — type + extension + magic bytes + size, archives refused | storage-key charset validation, `resolve_within` root check |
| **AI** | direct and indirect prompt injection, tool abuse, exfiltration, malicious RAG documents, instruction hijacking | tool authorization + argument validation (`tools/policy.py`), fenced prompts (`core/ai_guardrails.py`) | per-turn tool budget, graph step ceiling, output screening |
| **Infrastructure** | exposed secrets/DB/storage, SSRF, misconfigured CORS, insecure containers | `Settings.validate_production` refuses to boot on an unsafe config | loopback-only service ports, non-root image, CI scanning |
| **Client** | XSS, deep-link abuse, insecure local storage, hostile WebViews | stored-URL validation, no raw HTML rendering | `expo-secure-store` on native; CSP `default-src 'none'` |

### Assets worth attacking

User accounts and PII, developer accounts, inventory and pricing, leads (buyer
contact details), viewing requests, documents, 3D assets, AI conversations,
Gemini Live sessions, RAG knowledge, and the Gemini/OpenAI/Cohere API keys —
whose theft is a direct financial loss rather than a data loss.

---

## 3. Request path

```
Internet
  │  TLS (terminated at the edge)
  ▼
nginx ── request size · rate-limit zones · internal-path deny · server_tokens off
  │      docker/nginx/default.conf
  ▼
BodySizeLimitMiddleware ── 413 before anything allocates          §69
RequestContextMiddleware ── X-Request-ID, security event logging  §107
SecurityHeadersMiddleware ── CSP · HSTS · nosniff · frame-ancestors §45
TrustedHostMiddleware · CORSMiddleware                            §44
  ▼
FastAPI route
  ├── rate_limit(...) dependency        tiered, Redis-backed      §21
  ├── auth dependency                   identity + tenancy        §12–15
  └── Pydantic StrictModel              validation, no extras     §16–17
  ▼
Service layer ── business rules, ownership re-check, audit record
  ▼
Repository layer ── parameterised SQLAlchemy only
  ▼
PostgreSQL (never public)
```

Middleware is registered in `main.install_security_middleware`, which the test
suite also uses — security middleware that only exists in production is
security middleware nobody tests.

---

## 4. Authentication (§8–11)

**Passwords.** argon2id via passlib. bcrypt remains configured only so
pre-existing hashes verify; `deprecated="auto"` upgrades them on next login
(`core.security.needs_rehash`). Minimum length 12, maximum 128 — the maximum
matters because argon2 on an unbounded input is itself a denial of service.

**Tokens.** JWT, algorithm pinned to the configured one (never taken from the
token header). Every token carries:

- `jti` — so one token can be revoked (`revoked_tokens`);
- `tv` — the user's `token_version` at mint time, so *all* of a user's tokens
  can be invalidated at once without a table scan.

Access tokens are short-lived (60 min default); refresh tokens rotate on use
and the presented one is revoked as it is exchanged. Replaying a consumed
refresh token fails — which is what makes a stolen one detectable rather than
indefinitely useful.

`token_version` is bumped by `/auth/logout-all`, by a password change, and by a
password reset. All three therefore end every existing session immediately.

**Brute force.** `LoginGuard` counts failures per `(identifier, ip)`. Past
`LOGIN_FAILURE_THRESHOLD` each further failure doubles a temporary block, capped
at `LOGIN_BLOCK_MAX_SECONDS`. **The account is never disabled** — that would turn
this endpoint into a denial-of-service button against any known address.

**Enumeration.** A wrong password and an unknown address return an identical
401 with an identical body. `/auth/password/reset-request` always returns 202.

**MFA.** TOTP (RFC 6238) implemented on stdlib `hmac`/`hashlib` — the primitives
are the standard library's, only the RFC framing is ours. Enrolment stores the
secret but leaves `mfa_enabled` false until a code is verified, so a
half-finished enrolment cannot lock anyone out. Disabling requires a current
code, so a stolen access token is not enough to strip the second factor.
`MFA_REQUIRED_FOR_ADMINS` makes it mandatory for `DEVELOPER_ADMIN` and
`PLATFORM_ADMIN`; leave it off until those accounts have enrolled.

**Mobile storage.** `expo-secure-store` (Keychain / Keystore) on native.
Expo web falls back to `localStorage` — acceptable for the developer preview,
**not** for a production web build.

---

## 5. Authorization and tenant isolation (§12–15)

Roles: `USER`, `DEVELOPER_SALES`, `DEVELOPER_ADMIN`, `PLATFORM_ADMIN`.
Platform-level role lives on `users.role`; developer scoping is a
`developer_members` row, so one person can hold different roles at different
developers.

Dependencies in `api/dependencies/auth.py`:

| Dependency | Guarantees |
|---|---|
| `get_current_user` | valid, unrevoked, current-version access token; active user |
| `get_current_user_optional` | same, but anonymous is a *lower* privilege level, never a bypass |
| `require_platform_admin` | platform role only |
| `current_developer_id` | the caller is a member of the `developer_id` in the path |
| `current_developer_admin_id` | ...and is its admin — used for deletes |
| `authorized_kb` | the knowledge base belongs to a developer the caller is in |

**Cross-tenant reads answer 404, not 403.** A 403 confirms the id exists and
belongs to someone else, which is a working resource enumerator. This applies to
projects (`InventoryService._owned_project`), leads, knowledge bases,
conversations and voice sessions.

**Mass assignment.** Request bodies inherit `schemas.common.StrictModel`
(`extra="forbid"`): an undeclared field is rejected, not ignored. Registration
declares no `role`, `developer_id` or `is_active`; `/admin/.../members` refuses
to grant `PLATFORM_ADMIN`.

### Team management (`services/developer/members.py`)

A developer admin manages their own tenant's roster, so granting access no
longer needs a platform admin. The privilege containment is in four rules:

- **Tenant roles only.** `schemas.team.TenantRole` is a `Literal` of
  `developer_admin | developer_sales`. `PLATFORM_ADMIN` is unreachable from
  every code path a tenant admin can call — refused by the schema (422) before
  the service runs, and again by the service.
- **Never strand a tenant.** Demoting or removing the last `developer_admin` is
  refused (409), as is changing your own role — self-demotion is the usual way
  an organisation locks itself out, and recovery needs a platform admin.
- **`users.role` is kept in sync** with what memberships actually grant, so a
  removed member does not keep a stale platform-level claim of privilege.
- **Revocation is immediate.** Authorization re-reads `developer_members` on
  every request, so a removed member's still-valid JWT stops opening tenant
  doors at once — no token revocation needed.

Invitations (`developer_invitations`) follow the password-reset rules of §4:
only the SHA-256 of the token is stored, the token is returned exactly once (at
creation or reissue), and `POST /invitations/{preview,accept}` take it in the
**body** so it never reaches an access log or `Referer`. Expired, revoked,
spent and never-existed tokens all answer the same 404. An invitation addressed
to an email that already has an account can only be accepted while
authenticated as that account: the link chooses a tenant, it is not a
credential for someone else's account.

Every mutation is audited — `DEVELOPER_INVITED_MEMBER`,
`DEVELOPER_REISSUED_INVITE`, `DEVELOPER_REVOKED_INVITE`,
`DEVELOPER_ACCEPTED_INVITE`, `DEVELOPER_CHANGED_MEMBER_ROLE`,
`DEVELOPER_REMOVED_MEMBER` — with actor, target and role. The token itself is
never logged.

---

## 6. AI security (§22–31, §76, §86–88)

### Tool authorization

Every tool in `tools/registry.py` declares a `ToolAccess` level, checked by
`call_tool` against the authenticated `Principal` **before** dispatch. The order
is deliberate:

1. **budget** — a turn has `AI_MAX_TOOL_CALLS_PER_TURN` calls, shared across all
   agent nodes, so a looping agent stops on its own;
2. **authorization** — an unknown tool name is refused the same way an
   unauthorized one is, so probing the registry reveals nothing;
3. **argument validation** — model-supplied arguments are validated and clamped
   exactly like an untrusted request body: unknown keys rejected, types
   enforced, `limit`/`radius_km`/`latitude` clamped to the same ceilings the
   HTTP schemas use;
4. **the implementation** — which still performs its own ownership checks.

`gemini_declarations(principal)` publishes only the tools the caller may
actually invoke, so the model is never told about a tool it would be refused
for. That is usability, not the control — `call_tool` re-checks every call.

The registry contains no `execute_sql`, `execute_shell` or `fetch_url`. Natural
language becomes structured filters (`agents/extract.py`) which are validated by
Pydantic and executed as parameterised queries. The LLM never touches SQL.

### Prompt construction

`core/ai_guardrails.build_prompt` keeps SYSTEM INSTRUCTIONS, USER INPUT,
RETRIEVED DATA, TOOL OUTPUT and TASK in separate labelled sections. Untrusted
content is fenced, and fence markers are stripped from the content itself — so a
document cannot close its own fence and continue as instructions.

Retrieved text is **not** rewritten to remove instruction-like phrases. That
would mangle legitimate documents ("ignore the previous price list" is a real
sentence) while a determined injection would simply rephrase. Fencing plus a
system instruction that outranks content is the defensible position.

### Output policy

`screen_response` runs before any model text is persisted or returned:
credential-shaped strings are redacted; a response that starts reciting the
system prompt is replaced with a refusal in the caller's language. In
`graph/respond.py` a refusal falls back to the deterministic grounded summary —
strictly better than a leak.

### Execution limits

`AI_MAX_PROMPT_CHARS`, `AI_MAX_CONTEXT_CHARS`, `AI_MAX_TOOL_CALLS_PER_TURN`,
`AI_MAX_GRAPH_STEPS` (LangGraph `recursion_limit`) and `AI_TURN_TIMEOUT_SECONDS`
(`asyncio.wait_for` around the whole graph).

### Context isolation

One `conversations` row per `session_id`, reachable only by its owner. An
anonymous conversation can be adopted by the first signed-in caller and is then
closed to everyone else. No AI context, retrieval result or prompt is cached
across users.

---

## 7. RAG access control (§27–29, §79)

Every document carries a `visibility`:

| Visibility | Who can retrieve it | Default for |
|---|---|---|
| `public` | anyone, including anonymous chat users | brochure, FAQ, amenity, spec, delivery, policy, maintenance |
| `tenant` | members of the owning developer, and platform admins | price list, other |
| `private` | platform admins only | contract |

A developer can narrow this at upload time; the defaults mean they must opt
**in** to exposing something sensitive rather than opt out.

`RetrievalScope` is built from the authenticated principal — never from request
input — and applied as a SQL predicate over `documents` to the *candidate* set:
after both retrieval arms produce hits, before ranking, long before any text
reaches a model. Two consequences:

- **The vector index is not authorization-aware, and never has to be.** A vector
  hit is only a candidate id; it survives only if the authorization query
  permits it. Metadata copied into the vector store serves relevance, never
  permission.
- **A chunk with no `documents` row has no visibility, so only a platform admin
  can retrieve it.** That keeps pre-visibility legacy chunks out of tenant and
  public results.

`scope` is a required keyword argument on `HybridRetriever.retrieve` and
`KnowledgeRetrievalService.retrieve`/`answer`. An access-control parameter with
a default is one that will eventually be forgotten at a call site.

Client-supplied `KnowledgeFilters` can only *narrow*. A filter naming another
developer narrows to the empty set; it does not reach their documents.

---

## 8. Gemini Live (§6–7)

The permanent `GEMINI_API_KEY` never leaves the backend. Flow:

```
mobile → POST /api/v1/voice/token (authenticated)
       → backend mints a single-use, short-TTL ephemeral token
       → mobile holds the Live WebSocket with that token
       → function calls relay to POST /api/v1/voice/tool-call
       → executed by the SAME tool layer the text agents use
```

The ephemeral token is returned to the caller and nowhere else — not logged,
not persisted, not in the audit trail.

Abuse limits, because a stolen session is an unbounded bill (§7):

- `VOICE_MAX_CONCURRENT_SESSIONS` per user;
- `VOICE_MAX_SESSIONS_PER_DAY` per user;
- `VOICE_MAX_SESSION_SECONDS` — sessions past the cap are retired on the next
  mint, so a client that never hangs up costs a slot for at most that long;
- `RATE_LIMIT_VOICE_TOKEN` per minute at the HTTP tier.

Every session is recorded in `voice_sessions`: user, session id, start, end,
duration, tool-call count, termination reason. No audio. `VOICE_STORE_AUDIO`
defaults false and must stay false (§101).

`session_id` comes from the client and is a claim, not a credential: every
voice route verifies the session belongs to the caller, and `/voice/tool-call`
refuses a session that was never minted.

---

## 9. Files and object storage (§34–41)

**Validation** (`core/files.validate_upload`): non-empty, size ceiling, declared
content type on an allowlist, magic bytes matching that type, extension
consistent, archives refused. A declared type and an extension are both
client-controlled; the signature is the evidence.

SVG is deliberately absent from the image allowlist — it is an XML document that
can carry script, and serving one from our own origin is stored XSS.

**3D** (§38): format allowlist (`glb`, `gltf`), 80 MB cap, glTF magic bytes, no
archive under a `.gltf` name. Text glTF is additionally parsed and its
`buffers`/`images` URIs restricted — a `file://` or `http://127.0.0.1` reference
in a model is an SSRF primitive aimed at whatever loads it. Conversion and
heavy processing belong in an isolated worker, not the API process.

**Archives** are refused everywhere. Nothing in the product needs one, and
accepting them would pull in zip-bomb, traversal and recursion handling for no
gain. `.xlsx` is exempt from the archive check *only* in the spreadsheet path,
because OOXML is a zip container.

**Spreadsheets** (§84): size, row and column caps checked from the worksheet
dimensions *before* pandas materialises cells, plus a wall-clock timeout around
the whole import. `.xlsm`/`.xltm`/`.xls`/`.xlsb` are refused. Parser errors are
replaced with a generic message — library internals and file paths are not for
the caller.

**Paths.** Storage keys are minted by `StorageService.make_key` and validated
against a narrow charset on every read, write and delete; the local-filesystem
backend additionally proves the resolved path stays inside its root, so a
symlink cannot escape. Client filenames are sanitised to a display leaf and
never become paths.

**Buckets are private.** Reads are short-lived presigned URLs
(`S3_PRESIGN_EXPIRE_SECONDS`, 15 min). `S3_PUBLIC_BASE_URL` should only be set
for a genuinely public prefix. Uploads are server-side encrypted. Bucket
auto-creation is a local convenience and is refused in production, where the
bucket is provisioned by infrastructure with public access already blocked and
the app's IAM role holds no `CreateBucket`.

---

## 10. Data layer (§51–55)

- The application user is not a superuser and does not own the schema.
  Migrations run under a separate credential.
- Postgres binds to loopback in `docker-compose.yml` and is not published at
  all in a real deployment; it is reachable only over the `backend` network.
- TLS in transit; encryption at rest is the platform's (RDS/EBS/KMS).
- No custom cryptography anywhere. argon2, HMAC-SHA1 (RFC 6238), SHA-256 and
  `secrets.token_urlsafe` — all standard library or vetted packages.

**Backups (operational, not yet automated in this repo):** nightly encrypted
snapshots, 30-day retention, and a **restore rehearsal every quarter**. A backup
that has never been restored is a hypothesis, not a backup.

---

## 11. Logging, audit and monitoring (§56–58)

Two channels, deliberately separate:

- **`log_security_event`** — structured application log. High volume: 401/403/429,
  throttling, guardrail hits, tool denials. Feeds alerting.
- **`audit.record`** — a row in `audit_logs`. Reserved for actions someone may
  have to account for later: authentication outcomes, permission changes,
  inventory and document mutations, 3D uploads, lead **reads** as well as
  writes, admin actions.

Audit rows are written on their **own** session and committed independently of
the request transaction: a request that fails and rolls back must still leave
its trail. Audit writes are best-effort — a failed write logs loudly rather than
turning a successful business operation into a 500.

Fields: `occurred_at`, `actor_id`, `actor_role`, `developer_id`, `action`,
`resource_type`, `resource_id`, `result`, `ip`, `user_agent`, `request_id`,
`meta`. Nothing updates or deletes a row; the application role should hold
INSERT/SELECT only.

**Never logged:** passwords, API keys, refresh tokens, Gemini ephemeral tokens,
raw authorization headers, raw audio. `core.logging._redact` drops known key
names as a net; the audit table has no such net, so callers must not put
credentials in `meta`.

`X-Request-ID` correlates HTTP logs, agent runs, tool calls and audit rows. A
client-supplied value is constrained to `[A-Za-z0-9._-]{1,64}` before being
echoed, and it is **never** treated as authentication.

**Watch for:** unusual login patterns, sudden API-usage spikes, excessive AI
usage per user, repeated authorization failures from one identity, abnormal
upload volume, repeated failed voice sessions.

---

## 12. Errors and configuration (§59–60)

Production responses carry a generic message plus the request id. Stack traces,
SQL, driver text, filesystem paths, environment values and internal service
names go to the log. Validation errors echo field *names*, never submitted
values — a 422 on a password field must not print the password back.

`Settings.validate_production()` runs at startup and **refuses to boot** when
`ENV` is staging/prod and any of these hold: `DEBUG` on, a placeholder or short
`JWT_SECRET`, `CORS_ORIGINS` containing `*` or `http://`, `TRUSTED_HOSTS`
containing `*`, a well-known Postgres password, rate limiting or security
headers disabled, no `REDIS_URL`, `URL_ALLOW_HTTP` on, or `VOICE_STORE_AUDIO`
on. Outside production the same list is logged as warnings. Interactive docs are
disabled in production.

---

## 13. Secrets (§5, §96)

Never in git, RN source, Next client code, JS bundles, Docker images, logs or
error responses: `GEMINI_API_KEY`, `DATABASE_URL`, the DB password, S3
credentials, `JWT_SECRET`, OAuth secrets, `LANGSMITH_API_KEY`.

Local development uses `src/.env` (git-ignored; `.env.example` is the tracked
template). Production uses a secrets manager. Rotation is supported: changing
`JWT_SECRET` invalidates every token, and `token_version` allows a per-user
invalidation without one.

CI runs gitleaks over full history on every PR. **A committed secret is a
compromised secret** — rotate it, do not merely delete the commit.

> **Open item.** `frontend.zip` (220 MB) is committed at `f8b49d2`. Inspection
> shows it is a `node_modules` snapshot with no `.env` files, keys or
> credentials — so this is a repository-hygiene problem, not a credential
> exposure. It nonetheless exceeds GitHub's 100 MB per-file limit and burdens
> every clone and EAS build. Removing it requires a history rewrite
> (`git filter-repo`) before this branch merges, which invalidates existing
> clones and is therefore a deliberate decision, not a drive-by fix.

---

## 14. Supply chain and infrastructure (§61–64, §95–99)

`security.yml` runs on every PR and weekly on the default branch:

| Job | Tool | Gate |
|---|---|---|
| Secret scan | gitleaks, full history | any finding |
| Python dependencies | `pip-audit --strict` | any known vulnerability |
| Node dependencies | `npm audit` | high and above |
| Static analysis | bandit | medium severity + medium confidence |
| Container | Trivy image + config | HIGH/CRITICAL, fixed only |
| Security tests | `pytest tests/test_security_*.py` | any failure |

The application image is multi-stage — the compiler toolchain used to build
wheels never ships — runs as uid 10001, carries no secrets, and has a
healthcheck. Containers run with `no-new-privileges`.

Network segmentation: only nginx binds a public port. Postgres, Redis, MinIO,
Prometheus and Grafana are loopback-only locally and unpublished in production.
`/metrics`, `/api/v1/internal/` and the docs routes are IP-restricted at the
proxy in addition to their application-level guards.

**Environments** are separate — database, credentials, storage, API keys and
domain per environment. Development never points at production data; use
synthetic data (`src/scripts/seed.py`).

---

## 15. Privacy (§101–102)

Collected: name, email, phone, budget and preferences, viewing requests,
conversation transcripts. Only what the product needs.

- Raw voice audio is **not** stored (`VOICE_STORE_AUDIO=false`).
- Transcripts are stored when `VOICE_STORE_TRANSCRIPTS` is on, on the
  conversation row, and are deleted with the user (`ON DELETE CASCADE`).
- `AUDIT_RETENTION_DAYS` (365) is longer than application-log retention, which
  is the intended asymmetry — audit records answer questions months later.

**Not yet implemented:** self-service account deletion, data export, and a
retention job that prunes expired `revoked_tokens` and old `audit_logs`. Tracked
in `SECURITY_SPEC.md` §111.

---

## 16. Incident response (§103–104)

```
Detect → Contain → Investigate → Rotate → Patch → Recover → Review → Improve
```

| Scenario | First moves |
|---|---|
| **Compromised API key** (Gemini/OpenAI/Cohere) | Revoke at the provider, issue a new key into the secrets manager, redeploy. Ephemeral Live tokens expire on their own (10 min). Review `voice_sessions` and provider billing for the exposure window. |
| **Compromised developer account** | `POST /auth/logout-all` for that user (bumps `token_version`), force a password reset, require MFA enrolment, then read `audit_logs` filtered by `actor_id` to establish what was touched. |
| **Database leak** | Rotate `JWT_SECRET` (invalidates every token) and DB credentials, snapshot for forensics, assess which `documents.visibility` classes were exposed, notify per obligation. |
| **Object-storage exposure** | Re-assert the bucket's public-access block, rotate S3 credentials, re-issue affected object keys (keys are random UUIDs, so old presigned URLs die with the credential). |
| **AI abuse / cost spike** | Tighten `RATE_LIMIT_AI` and `VOICE_MAX_*`, identify the actor from `audit_logs` + `voice_sessions`, disable the account. |
| **Malicious document** | Delete the document (chunks and vectors cascade), review what the retrieval scope exposed it to, check guardrail events for the window. |
| **Account takeover** | `logout-all`, password reset, MFA, and audit review of everything that identity did. |

Rehearse quarterly: database restore, storage recovery, config recovery,
credential rotation.

---

## 17. What is deliberately not done

Being explicit about this is part of the document's job.

- **Malware scanning** of uploads (§36). The quarantine → scan → publish
  pipeline needs an external scanner and a worker; today validation is
  structural only. Uploads are private-bucket objects served with `nosniff` and
  a sandbox CSP, which bounds but does not eliminate the risk.
- **Background workers** (§71). Document ingestion, embedding and imports run
  in-request under timeouts and size caps. They should move to a queue before
  the inventory sizes get large.
- **CSRF tokens** (§47). Authentication is `Authorization: Bearer` only — no
  cookies, so there is no ambient credential for a cross-site request to abuse.
  The moment a cookie session is introduced, CSRF protection becomes mandatory.
- **Automated backups and restore rehearsal** (§53, §104) — infrastructure, not
  application code.
- **Security dashboard** (§109). The data exists in `audit_logs`; the
  platform-admin view does not.
- **Exports** (§82). None exist yet. `core/csv_safe.py` is ready for when they
  land — every exported cell must go through `escape_cell`, and the route must
  authorize, scope, rate-limit and audit.

---

## 18. Test coverage

The security suites are the executable half of this document.

| File | Covers |
|---|---|
| `tests/test_security_transport.py` | headers, HSTS, body limits, error sanitisation, request id, health disclosure |
| `tests/test_security_authz.py` | tenant isolation, IDOR, RBAC, mass assignment, token lifecycle, MFA |
| `tests/test_security_rag.py` | visibility, cross-tenant retrieval, vector-arm filtering, fence escape |
| `tests/test_security_ai.py` | tool authorization, argument validation, budgets, output policy, adversarial prompts |
| `tests/test_security_files.py` | magic bytes, traversal, archives, macro workbooks, glTF URIs, CSV injection |
| `tests/test_security_urls.py` | stored-URL schemes, SSRF, DNS-rebinding shape, markdown links |
| `tests/test_security_ratelimit.py` | tiers, login throttle, voice concurrency and duration caps |

Run them alone with `pytest tests/test_security_*.py`.
