# Mobile app — native-first architecture

The buyer app is built as a **native iOS/Android application**, not a responsive
version of the portal. Same design system (`frontend/shared/src/tokens.ts`,
Rubik, teal + AI violet) — different interaction model, navigation, layout and
component vocabulary.

See `docs/DESIGN_SYSTEM.md` for the shared visual language.

---

## 1. Platform layer

`src/lib/platform.ts` is where iOS and Android intentionally diverge. Nothing
else in the app branches on `Platform.OS`.

| Concern | iOS | Android |
|---|---|---|
| Press feedback | opacity dim (`pressOpacity`) | bounded material ripple (`ripple`) |
| Stack transition | `slide_from_right` + edge-swipe back | `fade_from_bottom` (shared-axis Z), system back |
| Modal presentation | `formSheet` with grabber, parent stays visible | `fullScreenModal` (no OS equivalent) |
| Tab bar | 88pt, 30pt bottom inset for the home indicator, hairline top border | 80dp, 14dp bottom, no border, elevation 8 |
| Depth | `shadowColor/Opacity/Radius/Offset` | `elevation` |
| Min touch target | 44pt | 48dp |
| Keyboard | bar stays, `KeyboardAvoidingView behavior="padding"` | window resizes, tab bar auto-hides |

`elevation(1|2|3)` and `hitSlopFor(size)` resolve to the right thing per
platform so call sites stay declarative.

## 2. Haptics

`src/lib/haptics.ts` — a *vocabulary*, not decoration. Every call no-ops on web.

- `select()` — moving through a set: tab change, chip toggle, gallery page
- `tap()` — a committed action: save, send, apply filters
- `press()` — a weightier commit: open 3D, start a voice session
- `success()` / `error()` — request resolved

The voice screen additionally announces every state transition through touch,
because the user may not be looking at the screen.

## 3. Native component set — `src/components/native.tsx`

| Component | Replaces the web pattern |
|---|---|
| `Touchable` | `<button>` — unified ripple/opacity + haptic + a11y state |
| `Sheet` | modal dialog / dropdown — drag-to-dismiss bottom sheet with snap points |
| `refreshControl()` | a "Refresh" button — pull-to-refresh |
| `Segmented` | radio group / select — iOS segmented control |
| `ListGroup` + `ListRow` | definition list / table — iOS Settings idiom with hairlines |

## 4. Screen-by-screen

**Home** — vertical scroll of **horizontal rails**, not one long list. Rails snap
to card width (`snapToInterval`) so flicks come to rest aligned. The search field
is a *tap target that navigates*, not an input — summoning the keyboard on a
browse screen is a web habit. Pull-to-refresh refetches both rails.

**Explore** — the search bar **is** the header; there's no title bar wasting
44pt. A sticky search + horizontal quick-filter rail stays put while results
scroll. Full filters live in a **bottom sheet** with draft state, so cancelling
doesn't mutate results, and a badge on the filter button counts what's active.
Sort is a sheet of rows, not a dropdown. Results use **FlashList** (recycling)
with `keyboardDismissMode="on-drag"`.

**Property detail** — **parallax hero** that drifts at half scroll speed and
zooms on over-pull. No nav bar: floating circular back/share/save controls sit
over the photo behind a gradient scrim, so the image gets the full 340pt. Body
sheet overlaps the hero by 24pt. Gallery paging fires a selection haptic. A
**sticky action bar** shows price + CTA, lifted clear of the home indicator via
`useSafeAreaInsets`.

**AI chat** — `KeyboardAvoidingView` offset by the tab-bar height on iOS;
`keyboardDismissMode="interactive"` so the keyboard follows the drag. Results
render as a **horizontal rail inside the conversation** rather than a vertical
list that would bury the thread.

**Voice** — full-screen modal, `fade` transition. Pulsing halo runs only while
the session is live. Results pinned in a rail above the safe area.

**Saved** — FlashList; the heart un-saves **in place** with a success haptic, no
drill-in.

**Profile** — grouped `ListRow`s (the platform idiom), language picker in a
sheet, and sign-out routed through the **native `Alert`** with a `destructive`
style rather than an in-page confirm.

## 5. Performance

- `FlashList` for every unbounded list; `estimatedItemSize` set per list.
- `expo-image` everywhere: `cachePolicy="memory-disk"`, blurhash placeholder,
  220ms fade — no layout shift, no pop-in.
- Card press prefetches the detail query before navigating.
- Parallax runs on `useNativeDriver: true` (UI thread, not JS).
- 3D viewer still mounts only inside its modal.

## 6. Verified

`tsc --noEmit` ✓ · `eslint --max-warnings 0` ✓ · `jest` 13/13 ✓ · web bundle
builds (18.8 MB) and renders with live backend data.

**Limitation:** verification ran through Expo web in headless Chromium. That
confirms layout, data flow and that nothing crashes — it **cannot** exercise
haptics, ripple, sheet gestures, parallax on the UI thread, or safe-area insets.
Those need a device or simulator:

```bash
npx expo start            # then i / a, or scan with a dev client
npx eas build -p android --profile preview   # installable APK
```
