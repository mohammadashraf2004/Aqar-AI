# Voice (Gemini Live) — integration notes

Spec §24–34. Architecture: **client-to-server** (spec §26). The browser holds the
Gemini Live WebSocket; the backend only mints tokens, executes tool calls, and
owns shared state. The `GEMINI_API_KEY` never leaves the backend (spec §27).

## Backend surface (built)

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET  /api/v1/voice/config` | none | model id, voice, sample rates, `enabled` flag. **No key.** |
| `POST /api/v1/voice/token` | **required** | mint a single-use, short-TTL ephemeral token + the Live `config` (system instruction + tool declarations). 501/503 when the SDK/key can't do it. |
| `POST /api/v1/voice/tool-call` | optional | execute a Gemini function call via `tools.registry.call_tool` — the **same** implementation the text agents use. Body `{session_id, name, args}`. |
| `POST /api/v1/voice/transcript` | optional | append `{role, text}` to the `conversations` row (gated by `VOICE_STORE_TRANSCRIPTS`; raw audio is never stored). |
| `POST /api/v1/voice/resumption` | optional | persist the Live session-resumption handle. |

`voice/gemini_live.py` isolates the `google-genai` SDK surface (token minting +
`live_session_config`). `services/voice/service.py` is the orchestration; it
reuses `tools/registry` and the `conversations` row, so **voice and text share
tools, services, DB, RAG, recommendation, finance and lead logic** (spec §25).

## Frontend responsibilities (not in this repo)

1. `GET /voice/config`; if `enabled`, `POST /voice/token` with the same
   `session_id` the text chat uses.
2. `client.aio.live.connect(model, config)` with the returned ephemeral token
   and `config`.
3. Mic: request permission → capture PCM16 mono at `input_sample_rate` → stream
   as realtime input. Play model audio at `output_sample_rate`.
4. **Barge-in**: on the Live `interrupted` event, flush queued playback
   immediately, then send the new user turn (spec §32).
5. On `tool_call`: `POST /voice/tool-call` for each function call, send the
   result back as a `function_response`, let Gemini continue (spec §28).
6. On `session_resumption_update`: `POST /voice/resumption` with the handle. On
   disconnect, reconnect with it; if that fails, start a fresh session seeded
   with a compact summary (spec §33).
7. Post input/output transcripts to `/voice/transcript` (with user consent).
8. Show connection / listening / speaking state and the live transcript.

## Verifying end-to-end

Needs a real `GEMINI_API_KEY` in `src/.env` and a `google-genai` version that
exposes `client.auth_tokens.create` (`>= 1.16`; this repo pins **2.20.0** —
0.3.0 did not have it, and `/voice/token` returned 501 forever). Without those,
`/voice/token` returns 501/503 by design (never the raw key). The tool bridge,
transcript, resumption and shared-state paths are fully testable offline and
covered by `tests/test_voice.py`.

### The token carries the session config

An ephemeral token's `live_connect_constraints` are what the Live API honours —
**not** the config the client passes to `connect()`. Minting with only a model
left the modality unset, the API defaulted to TEXT, and the model closed the
socket:

```
APIError 1007: The requested combination of response modalities (TEXT)
is not supported by the model
```

which surfaced in the app as an unexplained "lost the voice connection". So
`mint_ephemeral_token` takes `live_config` and bakes `live_session_config(...)`
into the constraint; the service builds the config *before* minting. The client
may then connect with an empty config and still get audio.

Reproduce the whole server half without a device:

```python
cfg = live_session_config(system_instruction="…", tool_declarations=[])
tok = mint_ephemeral_token(session_id="diag", live_config=cfg)
client = genai.Client(api_key=tok.token,
                      http_options=types.HttpOptions(api_version="v1alpha"))
async with client.aio.live.connect(model=settings.GEMINI_LIVE_MODEL, config={}) as s:
    ...   # "CONNECTED OK" means tokens, model id and config all line up
```

## Client notes (mobile)

* `@google/genai`'s root export resolves to a stub under Metro that throws
  "requires the web or Node specific implementation" on `live.connect`. The
  app pins the **web** build in `metro.config.js`; React Native's `WebSocket`
  is all it needs.
* Audio is `react-native-audio-api` (`src/lib/audio.native.ts`), loaded through
  a guarded `require` so Expo Go still runs everything else. Voice itself needs
  a **development build** — Expo Go has no microphone bridge.
* `AudioBufferQueueSourceNode.start()` in 0.13.3 defaults `offset` to `-1` and
  then rejects it; always call `start(0, 0)`.

Verify the exact current Live model id against the Gemini docs and set
`GEMINI_LIVE_MODEL` — it is configuration, never hard-coded in logic.
