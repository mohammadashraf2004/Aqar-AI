# Dev environment — operational runbook

Hard-won setup knowledge for this specific machine. Read this before touching
tooling; most of it is non-obvious and cost real debugging time to find.

Companion docs: `DESIGN_SYSTEM.md` (visual language), `MOBILE_UX.md` (native
app architecture), `FRONTEND_REMAINING.md` (build guide), `SECURITY_SPEC.md`
(queued security work).

---

## 1. The golden rule: run everything from WSL

Node, npm, Metro, Next, tests, EAS — **all from WSL**, never Windows.

Windows `npm install` fails on this repo: `@google/genai`'s `preinstall`
script and `react-native`'s very deep paths trigger `EPERM` under `cmd.exe`,
leaving a half-written `node_modules` with mismatched native binaries. That
produced a whole afternoon of phantom errors (`ajv` skew, missing rolldown
bindings, `@react-three` resolution failures).

```bash
cd "/mnt/d/realstate agent/mini-rag-tut-015/frontend"
npm install --legacy-peer-deps     # from WSL
```

`--legacy-peer-deps` is required — Expo's peer graph doesn't satisfy npm's
strict resolver. It also means **peer dependencies are never installed**, which is
the root of the hoisting rules in §4.

### Node 22 is the WSL default (was 18)

Expo SDK 54 wants Node ≥ 20; Ubuntu's apt Node here is 18.19.1. Rather than touch
the system package, Node 22 lives in the home directory and is picked up through
`~/.local/bin`, which already leads `PATH` (the adb shim in §3 uses the same trick):

```
~/.local/opt/node-v22.23.2-linux-x64/       # unpacked tarball, no sudo needed
~/.local/bin/{node,npm,npx,corepack}        # symlinks into it
```

`node -v` → `v22.23.2` in any new shell. To undo, delete those four symlinks and
Node 18 comes back. The old advice to borrow Windows' conda Node 22 for
`openapi-typescript` and Playwright is obsolete — WSL's own Node is 22 now.

---

## 2. WSL ↔ Windows boundaries that bite

| Symptom | Cause | Fix |
|---|---|---|
| Edits don't hot-reload (Metro or Next) | **WSL gets no inotify events for `/mnt/d`** | Restart the dev server. `npx expo start -c`, or `rm -rf .next && npm run dev`. Otherwise you're looking at stale code — this cost several confusing screenshot rounds. |
| `adb: failed to stat /home/mo/...` | Windows `adb.exe` can't read WSL paths | Copy the file to `/mnt/c/...` first, then install |
| `localhost:3001` refused from Windows browser, but works inside WSL | WSL2's localhost relay is flaky per-port | Use the WSL IP (`hostname -I`), or `wsl --shutdown` to reset the relay |
| `vitest` startup error re `node:util` `styleText` | Vitest 4 needs Node ≥ 20 | Pinned to Vitest 3 (see §4) |

---

## 3. Android emulator from WSL

The emulator is a **Windows** process; Metro runs in **WSL**. Bridge them:

### One-time: `adb` shim so WSL tooling can drive the emulator

```bash
mkdir -p ~/.local/bin
cat > ~/.local/bin/adb <<'SHIM'
#!/bin/sh
exec /mnt/c/Users/Win11/AppData/Local/Android/Sdk/platform-tools/adb.exe "$@"
SHIM
chmod +x ~/.local/bin/adb
export PATH="$HOME/.local/bin:$PATH"
```

Do **not** set `ANDROID_HOME` to the Windows SDK — Expo then looks for
`$ANDROID_HOME/platform-tools/adb` (a Linux binary that can't exist there) and
fails with `ENOENT`. Leave it unset so Expo finds the shim on `PATH`.

### Every time the emulator restarts

```bash
adb reverse tcp:8081 tcp:8081    # Metro
adb reverse tcp:5000 tcp:5000    # backend API
```

`adb reverse` maps the emulator's `localhost` to the host. **This is what makes
`EXPO_PUBLIC_API_URL=http://localhost:5000` work from inside Android** — without
it you'd need `10.0.2.2:5000`, since `localhost` on Android means the device.

`frontend/mobile/.env` (gitignored):
```
EXPO_PUBLIC_API_URL=http://localhost:5000
EXPO_PUBLIC_API_VERSION=v1
```

### Screenshotting the emulator

`screencap` warns about multiple displays and corrupts a piped PNG, and Git Bash
mangles `/sdcard/...` into a Windows path. Both must be worked around:

```bash
ADB=/c/Users/Win11/AppData/Local/Android/Sdk/platform-tools/adb.exe
MSYS_NO_PATHCONV=1 "$ADB" shell "screencap -p > /sdcard/s.png"
MSYS_NO_PATHCONV=1 "$ADB" pull /sdcard/s.png "C:\\Users\\Win11\\...\\shot.png"
```

### The AVD is fine — an earlier note here blamed it wrongly

An earlier version of this runbook claimed Expo Go SDK 52 could not run on the
installed `Resizable_Experimental` AVD (**API 37 / Android 17 preview**,
`android-37.1`, 16 KB pages — the only system image present) and told you to
install an API 34/35 image. That was wrong, and cost a detour.

Verified 2026-08-29: Expo Go SDK 52 (client 2.32.20) **launches normally** on
that AVD, and the EAS `preview` APK installs and starts too. The blank/blue
screen was a **JavaScript** crash at import time, not a native one — see below.

Don't download a new system image to chase a white screen. Check `adb logcat`
for `ReactNativeJS` first; a native page-size problem would fail earlier and
louder (`dlopen`, `SoLoader`, `WIN DEATH`) than a JS error does.

### Hermes has no `Intl.RelativeTimeFormat`

`@re/shared`'s `format.ts` built one at module scope:

```ts
const REL = new Intl.RelativeTimeFormat("en", { numeric: "auto" });   // ← threw
```

Hermes (React Native's engine, on both Android and iOS) implements
`Intl.NumberFormat`, `Intl.DateTimeFormat` and `Intl.Collator`, but **not**
`RelativeTimeFormat`, `PluralRules`, or `ListFormat`. `new undefined()` throws
`TypeError: Cannot read property 'prototype' of undefined` — while `@re/shared`
was still loading, so **every screen that imports from it died at once**.

Expo Router swallowed it per-route and logged only
`Route "./(tabs)/index.tsx" is missing the required default export`, which sends
you looking at the routes. The routes were never the problem. The tell is that
*every* route reports it, including trivial ones.

Fixed by building the formatter lazily with a plain-English fallback, plus a
regression test that deletes `Intl.RelativeTimeFormat` to stand in for Hermes.

**The rule this leaves behind:** nothing in `frontend/shared` may touch a
browser/Node-only global at module scope. It is imported by the mobile app, so
it runs on Hermes. Node and Vitest will not catch this — they have full ICU.

---

## 4. Dependency pins — what each prevents

All in `frontend/package.json` `overrides`. **Never remove one without reading
this table.**

| Pin | Prevents |
|---|---|
| `three@0.166.1`, `@types/three@0.166.0` | three r167+ uses `static {}` class blocks Metro can't parse → "Static class blocks are not enabled". 0.166 is also `expo-three`'s declared peer. |
| `@react-three/fiber@9`, `drei@10` (portal deps) | v9/v10 require React 19, which the portal is now on. v8 augmented the *global* `JSX` namespace; React 19 moved it to `React.JSX`, so on v8 every three element (`<primitive>`, …) stopped type-checking. |
| `nativewind@4.2.6`, `react-native-css-interop@0.2.6` | Was pinned to 4.1.23 because 4.2.x's babel plugin references `react-native-worklets/plugin`, absent on reanimated 3. SDK 54 brings reanimated 4 + `react-native-worklets`, so 4.2.x is now the correct pin — and 4.1.x does not work with React 19. |
| `react-native@0.81.5` (also a root devDependency) | Forces a **single hoisted copy**. NativeWind's `declare module "react-native"` lives in `react-native-css-interop` at the root; if react-native resolves to `mobile/node_modules` instead, the augmentation can't bind and **every `className` becomes a type error**. |
| `react@19.1.0`, `@types/react@~19.1.10` (root devDependencies) | One React for the whole workspace — mobile and portal both. Declared at the root so react-native (also at the root) resolves matching types; when the portal still held React 18 and won the hoist, every mobile component became *"cannot be used as a JSX component … 'bigint' is not assignable to ReactNode"*. See §9. |
| `react-native-svg`, `react-native-gesture-handler`, `react-native-reanimated` (root devDependencies) | Declared at the root purely to force one hoisted copy, because packages that hoist there need them and only declare them as **peers** — which `--legacy-peer-deps` never installs. See §9. |
| `schema-utils@3.3.0`, `ajv-keywords@3.5.2` | ESLint pins `ajv@6`; `schema-utils@4` pulls `ajv-keywords@5` needing `ajv@8`. npm hoists v6 and does **not** nest v8 → `expo-router`'s config plugin dies with `MODULE_NOT_FOUND: ajv/dist/compile/codegen`. **This failed two EAS builds** at the "Read app config" phase. |
| `jsdom@25` (portal devDep) | jsdom 30 pulled an ESM-only encoder Node 18 couldn't `require`. Node is 22 now, so this pin is probably liftable — untested. |
| `vitest@3` | Vitest 4 needs Node ≥ 20. Node is 22 now, so this pin is probably liftable — untested. |

### Overrides only apply on a fresh resolve

`npm install` reuses existing lockfile entries and **silently ignores new
overrides**. To actually apply one:

```bash
rm -rf node_modules */node_modules package-lock.json
npm install --legacy-peer-deps
```

This is why the first `ajv` fix appeared to do nothing.

### After `expo install --fix`

It updates `package.json` but can leave a **duplicate `react-native`** (one in
`mobile/node_modules`, one at root). Always verify:

```bash
find . -maxdepth 4 -path "*node_modules/react-native/package.json" \
  | while read f; do echo "$f $(grep -m1 '"version"' $f)"; done
# expect exactly ONE line
```

---

## 5. Test suites

```bash
cd frontend
npm run typecheck        # tsc across shared + portal + mobile
npm run lint             # eslint --max-warnings 0
npm test                 # shared 29 · portal 6 · mobile 13 — all green
```

Mobile jest specifics (`mobile/jest.config.js`):
- `lucide-react-native` is mapped to its **CJS** build — jest-expo resolves the
  `react-native` export condition to `.mjs`, which babel-jest won't transform.
- `babel.config.js` drops the NativeWind JSX transform when `NODE_ENV=test`;
  NativeWind's jsx-runtime needs Metro's resolver, which jest doesn't have.
- Portal's `vitest.setup.ts` extends matchers manually — the hoisted
  `@testing-library/jest-dom` can't resolve the workspace-local `vitest`.

Everything is slow on `/mnt/d` (mobile jest ≈ 3 min). That's the mount, not the
tests.

---

## 6. EAS builds

```bash
cd frontend/mobile
npx eas-cli@latest build --profile development
```

- **EAS builds from git, not your working tree.** Commit first, always — the
  first failed build used a commit from hours earlier.
- EAS correctly detects the workspace root at `frontend/` (confirmed in worker
  logs: `/home/expo/workingdir/build/frontend/node_modules/`). The monorepo is
  not a problem.
- **Duration is the tell.** A real native build with `expo-gl`, `expo-image`,
  `expo-blur`, `expo-haptics`, `bottom-sheet`, `react-native-svg` takes
  **10–20 min**. Under ~2 minutes means it died in config/install.

### Reading build logs

The log URL from `build:list --json` returns **Brotli**-compressed data —
`gunzip` fails and `strings` yields noise. Decompress with Node:

```bash
node -e '
const zlib=require("zlib"),fs=require("fs");
fs.writeFileSync("/tmp/log.txt", zlib.brotliDecompressSync(fs.readFileSync("/tmp/raw.bin")));
'
```

There's a poller at
`…/scratchpad/watch3.sh` that follows a build to a terminal state.

### Installing the resulting APK

EAS builds in the cloud; **nothing lands on your machine automatically**.

```bash
# download to a Windows-visible path (adb.exe cannot read WSL paths)
cd /mnt/c/Users/Win11/Downloads
curl -L -o devclient.apk "<APK URL from EAS>"
/mnt/c/Users/Win11/AppData/Local/Android/Sdk/platform-tools/adb.exe \
  install -r -d /mnt/c/Users/Win11/Downloads/devclient.apk
```

Then `npx expo start --dev-client` (the flag matters — without it Metro serves an
Expo Go URL the dev client rejects).

---

## 7. Backend

> **`pytest` resets the dev database.** The `db`-marked tests run against the
> same `re-dev-db` the apps use and drop its tables, so a full suite run wipes
> any seeded inventory and can leave a test fixture behind (`Shared State Proj`).
> Re-seed afterwards:
> ```bash
> python -m scripts.seed                  # admin + demo developer
> python -m scripts.seed_demo_inventory   # 4 projects / 16 units; --purge to undo
> ```


```bash
cd "/mnt/d/realstate agent/mini-rag-tut-015/src"
conda activate realstate            # WSL: /home/mo/miniconda3/envs/realstate
uvicorn main:app --host 0.0.0.0 --port 5000 --reload
```

- DB is the docker container **`re-dev-db`** on host port **5544**; `src/.env`
  points at it. `docker start re-dev-db` if it isn't up.
- Alembic runs from `src/`.
- The Windows env `realestate-mvp` (Python 3.10) also works and is what the
  158-test suite was validated against:
  `C:/Users/Win11/miniconda3/envs/realestate-mvp/python.exe -m pytest`
- Chat / RAG / voice need real `OPENAI_API_KEY`, `COHERE_API_KEY`,
  `GEMINI_API_KEY` in `src/.env`. Without them the server boots fine and those
  endpoints return 501/503 by design.

---

## 8. Ports

| Port | Service |
|---|---|
| 5000 | FastAPI backend |
| 3001 | Next.js developer portal |
| 8081 | Metro (mobile) |
| 5544 | Postgres (docker `re-dev-db`) |

Start order: backend → portal / Metro.

---

## 9. The React 19 migration (mobile SDK 54 + portal Next 15)

Done 2026-08-29, to get the app onto a physical iPhone (see §10). Mobile moved
first and forced React 19; the portal followed the same day so the workspace
would hold one React rather than two. End state:

- **mobile** — expo 54.0.37 · react-native 0.81.5 · expo-router 6 ·
  reanimated 4 (+ `react-native-worklets`) · flash-list 2 · nativewind 4.2.6
- **portal** — next 15.5.24 · `@react-three/fiber` 9 · `drei` 10
- **both** — react 19.1.0 · typescript 5.9

### Code changes the upgrade actually required

| Change | Why |
|---|---|
| `expo-file-system` → `expo-file-system/legacy` in `Unit3DViewer.tsx` | SDK 54 replaced the module with a `File`/`Directory` class API; `cacheDirectory`/`getInfoAsync`/`downloadAsync` now live behind `/legacy`. |
| Dropped `estimatedItemSize` from both `FlashList`s | Removed in FlashList 2 — it measures on its own. |
| `PropertyCard.test.tsx` now `await`s `render` | **RNTL 14 made `render` async.** Without the await, `screen` is still the placeholder and every query throws ``​`render` function has not been called``. |
| `react-test-renderer` → `test-renderer` | RNTL 14 peer-depends on `test-renderer@1`, the replacement for the deprecated React Test Renderer. |
| `metro.config.js` appends to `watchFolders` instead of replacing | Expo's default config adds the workspace root for monorepos; overwriting the array dropped it (`expo-doctor` flags this). |

### One React, workspace-wide — and the hoisting rule that outlives it

Mobile needed React 19 for SDK 54, the portal was Next 14 / React 18, and for a
few hours the workspace ran both. That is resolved: **the portal was taken to
Next 15.5.24 + React 19.1.0 + `@react-three/fiber@9` / `drei@10`**, so there is
now exactly one `react`, one `react-dom` and one `@types/react` in the tree —
verify with:

```bash
find . -path "*/node_modules/react/package.json" -not -path "*/node_modules/*/node_modules/*"   | while read f; do echo "$(grep -m1 '"version"' $f) $f"; done
# expect exactly ONE line
```

The Next 15 upgrade needed **no source changes at all** — every page is a client
component using `useParams()`, so the async `params`/`searchParams` migration
didn't apply, and `next build` produced all 10 routes first try. R3F v9 likewise
needed none: v8 augmented the *global* `JSX` namespace, v9 augments `React.JSX`
where React 19 moved it, so `Model3DPreview.tsx` type-checks untouched.

**The rule that still matters**, because `--legacy-peer-deps` means peer
dependencies are never installed: *a package that hoists to the root can only
resolve peers that are also reachable from the root.* Three root devDependencies
exist purely to guarantee that, and deleting them re-breaks things:

- `react-native-svg` — `lucide-react-native` hoists to the root and peer-needs it.
  Without it `LucideProps extends SvgProps` resolved to nothing and every icon
  lost its `color` prop at type-check time.
- `react-native-gesture-handler`, `react-native-reanimated` — `@gorhom/bottom-sheet`
  hoists to the root and peer-needs both. Metro found them either way (its
  `nodeModulesPaths` spans both trees) but **Jest uses plain Node resolution and
  could not**, so `PropertyCard.test` died on `Cannot find module
  react-native-gesture-handler`.

That second one is the general trap: *Metro resolving fine is not evidence the
tree is right.* Jest and `tsc` are stricter, and they are where you'll see it.

### NativeWind's interop drops a **function** `style` on `Pressable`

The single highest-value gotcha in this repo, and it is broader than it first
looked. NativeWind wraps RN components so `className` can work
(`react-native-css-interop`'s `interopComponents` map). When that wrapper merges
styles it walks objects and arrays only — see `collectInlineRules` in
`react-native-css-interop/dist/runtime/native/native-interop.js`, which handles
`Array.isArray(target)` and then object targets, and has no branch for a
function. So on a `Pressable` carrying **both** a `className` and the
`({ pressed }) => ({…})` style form you need for press feedback, the entire
inline style object is thrown away — not just its `backgroundColor`.

An earlier version of this note said only `backgroundColor` was lost. That is
what it looks like on a small element, but the loss is total, and the rest of it
is what actually disfigured the app:

| Component | What the dropped style held | How it shipped |
|---|---|---|
| `Button` | `height`, `paddingHorizontal`, `borderRadius` | square slab hugging its label, no padding — see the Profile "Sign in" |
| `IconButton` | `width`, `height`, `borderRadius` | icon-sized square, misaligned with the composer |
| `Chip` | `borderRadius: 999`, `minHeight`, padding | rectangles instead of pills, app-wide |
| `Segmented` | selected `backgroundColor` | the selected segment had no pill at all |
| voice orb / home search pill | `backgroundColor` | invisible: white on white |

Nothing errors, and layout classes on the *same* element still apply, so the
result reads as a design that was never finished rather than as a bug.

The escape hatch is a per-element prop, read in css-interop's `wrap-jsx`:

```tsx
<Pressable cssInterop={false} style={({ pressed }) => ({ backgroundColor: c })} />
```

**The rule: on a Pressable, style by value or style by class — never both.**
`Touchable` (`src/components/native.tsx`), `Button`, `IconButton` and `Chip`
therefore hard-code `cssInterop={false}` and describe themselves entirely in
style objects; `Touchable` no longer accepts a `className` at all, so the
mistake cannot be reintroduced from a call site.

### An elevated `Pressable` on Android tints its own background

Related, and it survives the fix above. A `Pressable` that carries **both**
`android_ripple` and an `elevation` composites its ripple layer over its own
background: the home search field measured `#F4F4F5` where `surface-0`
(`#FFFFFF`) was asked for, under a square shadow that ignored its `999` radius.
A plain elevated `View` (Explore's search field) and a non-elevated Pressable
(`Chip`) both render correctly, which is how the pair was isolated.

Split the two roles, the way `Button` already does — outer `View` owns
`backgroundColor` + `borderRadius` + `elevation`, inner `Touchable` owns the
press and clips with `overflow: "hidden"`.

### npm leaves stale nested copies behind

Every version change above needed the same manual cleanup, because `npm install`
reuses lockfile entries and will happily keep a nested copy that **no longer
satisfies the declared range** — `portal/node_modules/react@18.3.1` survived a
bump to `19.1.0`, and `mobile/node_modules/typescript@5.7.3` survived a bump to
`~5.9.2`. `npm ls` looks fine; the wrong copy is what actually loads. When a
version bump appears to do nothing:

```bash
# drop the stale entry from package-lock.json "packages", delete the directory,
# then reinstall — see §4 "Overrides only apply on a fresh resolve"
rm -rf portal/node_modules/react portal/node_modules/react-dom
npm install --legacy-peer-deps
```

`npx expo-doctor` catches this class of problem — its duplicate-dependency check
is what surfaced the two Reacts. It reports **18/18** on a clean tree.

---

## 10. Running on a physical iPhone, for free

Free means **Expo Go** — a development build on a real iPhone needs the $99/yr
Apple Developer Program (a free Apple ID cannot provision a device through EAS,
and there's no Mac here for Xcode sideloading).

**The SDK must match the Expo Go on the phone.** The App Store ships exactly one
Expo Go, supporting exactly one SDK, and serves older devices the newest build
their iOS can run. This phone gets the **SDK 54** client — that is why the project
targets 54 and not the current 57. Android is not constrained this way: Expo CLI
sideloads the matching client, and the APK for any SDK is downloadable:

```
https://github.com/expo/expo-go-releases/releases/download/Expo-Go-54.0.8/Expo-Go-54.0.8.apk
```

Check what a given SDK pairs with:
`curl -s https://api.expo.dev/v2/versions/latest | jq '.data.sdkVersions["54.0.0"]'`

### Point the phone at Windows, not at WSL

This is the part that silently fails. Metro runs **inside WSL**, on the WSL NAT
address — and `expo start --lan` prints *that* address (`192.168.246.42`). Nothing
on the Wi-Fi can reach it. The phone must use the **Windows** Wi-Fi IP:

```
exp://192.168.1.9:8081        # Expo Go  → not the 192.168.246.x that Metro prints
http://192.168.1.9:5000       # the API  → already in mobile/.env
```

What makes the Windows IP work, all already in place:

| Piece | State |
|---|---|
| `netsh interface portproxy` 0.0.0.0:8081 → WSL IP | set |
| Firewall: inbound 8081 (rules "Metro 8081", "Metro 8081 (LAN only)") | set |
| Firewall: inbound for `envs/realestate-mvp/python.exe` on the Public profile | set — this is what lets the phone reach the API |
| Backend bound to `0.0.0.0:5000`, not `127.0.0.1` | set |

**The portproxy goes stale.** The WSL IP changes on every `wsl --shutdown` /
reboot, and the phone then just hangs on "Downloading JavaScript bundle". Re-point
it (elevated PowerShell):

```powershell
$wslIp = (wsl -d Ubuntu -e bash -lc "hostname -I").Trim().Split()[0]
netsh interface portproxy delete v4tov4 listenaddress=0.0.0.0 listenport=8081
netsh interface portproxy add    v4tov4 listenaddress=0.0.0.0 listenport=8081 connectaddress=$wslIp connectport=8081
netsh interface portproxy show all
```

Verify from Windows before blaming the phone — both must return 200:

```powershell
(Invoke-WebRequest http://192.168.1.9:8081/status -UseBasicParsing).StatusCode
(Invoke-WebRequest http://192.168.1.9:5000/api/v1/healthz -UseBasicParsing).StatusCode
```

The emulator does **not** use any of this — it goes through `adb reverse` (§3),
which is why the emulator can work while the phone doesn't.
