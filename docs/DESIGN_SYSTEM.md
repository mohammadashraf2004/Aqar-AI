# Design system — Aqar AI

Single source of truth: **`frontend/shared/src/tokens.ts`**. The two Tailwind
configs (`mobile/tailwind.config.js`, `portal/tailwind.config.ts`) mirror it
because neither build can consume the TS module at config time — **change the
token file first, then mirror**.

Derived from a `ui-ux-pro-max --design-system` query for *"real estate property
marketplace premium trust"*, with three deliberate departures noted below.

---

## One product, two devices — how the palette is applied

Both apps draw from the same tokens, so the identity can't come from *which*
colours are used. It comes from **where the saturation goes**:

> **Saturated chrome framing quiet white documents.**

- **Chrome** — the persistent furniture — carries `gradient.brandDeep`, with the
  active destination marked by a filled `gradient.brand` capsule and a teal-tinted
  glow. Mobile puts this in the masthead and the floating tab bar; the portal runs
  the identical treatment down the left rail and across the login hero.
- **Documents** — cards, tables, forms — stay white on `surface-50`, always. This
  is where the work happens and colour would only compete with the data.
- **Navy is reserved.** `gradient.ai` means "this is the AI" and nothing else —
  the Assistant tab, the assistant panel, AI-sourced lead counts. Spending it on
  ordinary chrome breaks the code that teaches users what the navy means.
  The ramp runs navy → `brand.500`, so the assistant reads as part of this
  product rather than a chatbot bolted onto it, while still starting from a
  colour the brand chrome never uses.

The gradient ramps are canonical in `tokens.ts` (`gradient`). Mobile feeds the
tuple straight to `LinearGradient`; the portal mirrors each pair into
`backgroundImage` in its Tailwind config as a 135° `linear-gradient`, matching
`LinearGradient`'s `{x:0,y:0} → {x:1,y:1}` direction.

Only the chrome's *shape* differs, because the device does: a floating pill bar
along the bottom of a phone, a fixed rail down the side of a desktop.

---

## Palette

| Role | Token | Hex | Used for |
|---|---|---|---|
| Primary | `brand.700` | `#0F766E` | Primary CTAs, active nav, links, key figures |
| Primary tint | `brand.50` | `#F0FDFA` | Selected rows, payment-plan header, badges |
| Accent | `accent.700` | `#0369A1` | Secondary/informational emphasis, "thinking" state |
| AI | `ai.600` | `#1E4785` | Assistant, chat, voice, match scores — **only** AI surfaces |
| Gold | `gold.600` | `#D97706` | Verified / premium markers |
| Ink | `ink.900…200` | `#0B1220`→`#CBD5E1` | Text and structure (slate-cool) |
| Surface | `surface.0…300` | `#FFFFFF`→`#CBD5E1` | Backgrounds, cards, dividers |
| Status | `success` `warning` `danger` `info` | 50/500/600/700 each | Availability, validation, alerts |

**Teal, not emerald.** The tool's evidence for real estate is "trust teal +
professional blue"; the previous emerald read as eco/fintech. AI keeps a
separate navy so a buyer can always tell what the machine produced.

**Navy, not violet.** The AI surfaces were violet until 2026-08-29. Violet
separated cleanly but sat outside the palette — next to teal chrome and gold
premium markers it read as a sticker applied to the product rather than part
of it. Navy is the same distance from teal in hue while sharing its coolness
and low saturation, and it lets `gradient.ai` land on `brand.500`, tying the
assistant into the brand instead of holding it apart.

**The orb answers your voice.** The voice orb is not a circle — it is a blob
whose rim is a circle modulated by three sine harmonics turning at different
speeds, with the amplitude tied to the microphone level. A shape that only
scaled read as a progress spinner; a rim that ripples when you speak and
settles when you stop is what proves the microphone is actually open, and it
reads from across a room. The level is run through an envelope follower first
(fast attack, slow release) — raw RMS bound straight to a shape looks like a
fault, not a voice. The path is rebuilt per frame in a Reanimated worklet, so
it never competes with React for the main thread; `WaveOrb.test.ts` pins the
geometry, including that the loudest crests still fit inside their canvas.

**Whose turn it is, in colour.** On the voice screen the two live states take
the two ends of the palette — `brand` while it listens to you, `ai` navy while
it speaks — because they have to be told apart at a glance from across a room.
Two shades of one hue would not have done it.

Every semantic colour is a **scale**, not a flat value — `text-danger` alone
resolves to nothing. Always use a shade: `text-danger-600`.

## Typography — Rubik

One variable family, `400/500/600/700`, covering **latin + arabic** subsets.
Mobile loads it via `@expo-google-fonts/rubik`; portal via `next/font/google`
with `--font-rubik`.

> The tool suggested Cinzel/Josefin Sans. **Rejected** — Cinzel has no Arabic
> glyphs, which would break every RTL screen in an Egyptian product. Rubik keeps
> one typographic voice in both directions.

Scale (modular, 12→44): `xs 12 · sm 14 · base 16 · lg 18 · xl 20 · 2xl 24 ·
3xl 30 · 4xl 36 · display 44`. Body line-height never below 1.5; headings
tighten as they grow. Money and counts use `tabular` / `font-variant-numeric:
tabular-nums` so columns align.

## Spacing, radius, elevation

- **Spacing** on a 4/8 rhythm: `4 8 12 16 24 32 48 64`. Section spacing tiers:
  16 / 24 / 32.
- **Radius**: `xs 6 · sm 10 · md 14 · lg 18 · xl 24 · 2xl 32 · pill 999`.
- **Elevation** replaces glassmorphism (the tool's style pick). Backdrop blur
  costs GPU in RN lists and hurts contrast in a data-dense portal. Four steps:
  `xs sm md lg`, plus `brand`/`ai` coloured glows for hero surfaces only.

## Motion

`motion.duration` = `instant 100 · fast 160 · base 220 · slow 320 · deliberate 480`,
chosen by distance and complexity — never one duration everywhere. Portal honours
`prefers-reduced-motion` globally in `globals.css`; the mobile voice orb stops
its loop whenever the session is inactive.

## Icons

**Lucide only** — `lucide-react` (portal), `lucide-react-native` (mobile). No
emoji as structural icons: they're font-dependent, inconsistent across platforms,
and can't be themed. One stroke weight (`2`), token sizes (`14/16/20/24/28/40`).
Decorative icons get `aria-hidden`; standalone icon controls get an
`accessibilityLabel` / `aria-label`.

## Interaction rules

- Touch targets ≥ 44pt (iOS) / 48dp (Android) — `touch.min` / `touch.comfortable`.
  Small icons get `hitSlop`.
- Press feedback is **opacity/colour only**, never layout-shifting transforms.
- Disabled controls carry real `disabled` + `accessibilityState`, not just dim styling.
- Keyboard focus rings are never removed; the portal defines a global
  `:focus-visible` ring.
- Status is never conveyed by colour alone — every badge carries a text label.

## Component inventory

**Mobile** (`mobile/src/components/ui.tsx`): `Screen` `Card` `Text` `Display`
`Heading` `Subheading` `Eyebrow` `Muted` `Button` `IconButton` `Chip` `Badge`
`Skeleton` `Divider` `SectionHeader` `Stack`.
Button variants: `primary · secondary · ghost · ai · danger · onDark`
(`onDark` exists because `secondary`'s dark label is unreadable on a dark card).

**Portal** (`portal/src/components/ui.tsx`): `Card` `PageHeader` `Button` `Input`
`Select` `Badge` `ErrorBox` `Empty` `Skeleton` `StatCard` `DataTable`.
`DataTable` scrolls inside its own `overflow-x-auto` container so the page never
scrolls sideways; rows are keyboard-operable when clickable.

## Verification performed

Rendered in headless Chromium at 390×844 (mobile) and 1440×900 (portal). Three
defects found and fixed from the first screenshot pass:

1. AI hero body copy at `ink.300` on `ink.900` — below 4.5:1. Now `surface.200`.
2. The AI glow painted over that copy (absolute elements stack above
   siblings in RN regardless of order). Now explicit `zIndex`, and dimmed to /20.
3. "Type instead" used `secondary` on a dark card — dark label on dark fill.
   New `onDark` variant.

Also caught at runtime: `useAnimatedValue` (voice orb pulse) only exists in
React Native 0.77+; this project is on 0.76. Replaced with
`useRef(new Animated.Value(0)).current`.

## Working notes

**Hot reload does not work here.** WSL cannot receive inotify events for files
on `/mnt/d`, so neither Next's fast refresh nor Metro's fires for edits made
from Windows. Restart the dev server (`npx expo start -c`, or
`rm -rf .next && npm run dev`) to see changes — otherwise you are looking at
stale code.

**Toolchain pins** these changes required (all in `frontend/package.json`
overrides or workspace devDeps):

| Pin | Why |
|---|---|
| `vitest@^3` | v4 needs Node 20+ (`node:util` `styleText`); WSL has Node 18 |
| `jsdom@25` (portal) | jsdom 30 pulls an ESM-only encoder Node 18 can't `require` |
| `vite@^6` + `@vitejs/plugin-react@^4` | plugin-react 6 expects Vite 7 |
| `moduleNameMapper` → lucide CJS | jest-expo resolves lucide's `react-native` condition to `.mjs`, which babel-jest won't transform |
| `vitest.setup.ts` extends matchers manually | hoisted `@testing-library/jest-dom` can't resolve the workspace-local `vitest` |

Upgrading WSL to Node 20+ would let most of these float back up.
