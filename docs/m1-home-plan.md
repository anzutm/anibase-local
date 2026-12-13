# Home Surface Audit & Improvement Plan

Date: 11 December 2026
Status: `implemented` — verified (execution order: A → D → C → B → E)
Surface: Home (`/`) — `templates/index.html`, `static/css/home.css`, `static/js/home.js`, `static/js/home-motion.js`, `static/js/home-scatter.js`
Backend: `anibase/web/routes_pages.py` (`index()`), `anibase/web/helpers.py` (`get_anime()`, `get_movies()`), `anibase/web/api/library_routes.py`, `anibase/web/api/tracking_routes.py`

## Scope and constraints

- This audit is static/read-only. No screenshots or browser measurements were taken; all visual claims below must be confirmed in a browser before implementation.
- Home is a Locked v2 surface per `AGENTS.md:73-78`. The layout, hero composition, resume strip, collection grid, and dock structure must not be redesigned in this work.
- Any touch to Home CSS or JS must follow `AGENTS.md` §6: `--v2-*` tokens, four-theme parity (Blue, Green, Orange, Crimson Rose), `node --check` on touched JS, CSS brace balance, bumped cache-busters, and targeted tests.
- Filename follows the requested `docs/mX-nama-plan.md` pattern as `docs/m1-home-plan.md`; rename if the milestone number differs.

## Approved decisions

1. Hero CTA without resume: label **View Details** (detail page stays the destination).
2. Hero selection: random per browser session — the same five slides follow the visitor across refreshes and internal navigation, then re-roll when the session ends.
3. Stale resume entries: dropped silently.
4. Language: `<html lang="en">`; `lang="ja"` only on titles detected as Japanese.
5. Movie progress: stored/rendered as 0–100 percent; completion threshold 90%.
6. Neutral whites/blacks/shadows may remain; tokenize only exact token matches and accent/semantic colors.
7. Filter persistence: reset on reload (persistence deferred).
8. Posters: serve the local placeholder immediately and warm the cache asynchronously.
9. Test repairs/additions are in scope and run early in Batch E.
10. No hero pause control.

## Implementation status (11 December 2026)

| Batch | Status | Notes |
|---|---|---|
| A — tokens, static a11y, poster fallback | Done | Tokens, `lang`, chip/sort semantics, live regions, grid + scatter poster fallback. |
| D — backend contract | Done | D1 movie percent, D2 session-seeded hero, D3 stale history, D4 DB error state, D5 status validation, D6 async poster warm (4 slots). |
| C — frontend behavior | Done | Resume-removal error toast, ARIA sync, dynamic poster fallback, dead `#animeSearch` removed, movie progress wired. |
| B — responsive/copy | Partially done | CTA copy and dead reveal selectors fixed. Fixed scatter heights (M8) left unchanged: browser measurement showed 250–300 px of intended breathing room and changing it would re-flow the locked composition. Hero mobile collapse (H4) found and fixed. |
| E — tests | Done | New `tests/test_home.py` (7 cases), stale imports repaired, countdown test moved to `home.js`. |

Browser verification used a live run at 1440, 1024, 768, and 500 px. New regression found during that pass: at `max-width: 860px` the hero used `height:auto`, so the percentage-height parallax layers collapsed and the backdrop image rendered at zero height (black hero). Fixed by pinning `.parallax__visuals` to the header box in the same media query. Verified: backdrop image height 515 px after the fix.

Four-theme parity was checked by reading computed styles for `--home-accent`, `--home-completed-dot`, `--home-danger`, the completed badge border/glow, and the ambient gradient. Each theme resolves its own accent (`#3b82f6`, `#10b981`, `#f59e0b`, `#e11d48`) and no literal blue/green remains. Keyboard check: controls are native buttons, `aria-expanded` tracks popovers, `Escape` closes them, and chip/sort state is mirrored in `aria-pressed`.

Hero selection was revised the same day from daily-deterministic to per-session random. A live check confirmed the same five slides across reloads in one client and a different set in a fresh client.

## Page map

| Region | Markup | Primary styling / behavior |
|---|---|---|
| Cinematic hero (4-layer parallax, up to 5 slides, pagination) | `templates/index.html:16-124` | `home.css` Act 1; `home-motion.js` slideshow + parallax |
| Resume / Continue Watching strip | `templates/index.html:126-157` | `home.css` resume band; `home.js` remove + progress |
| Collection section (scatter stage + grid) | `templates/index.html:159-363` | `home.css` scatter/grid; `home-scatter.js` engine |
| Anime cards (status badge, airing countdown, overlay, progress) | `templates/index.html:166-265` | `home.css`; `home.js` countdown |
| Movie cards | `templates/index.html:267-332` | `home.css`; `home.js` filtering/sorting |
| Empty / no-filter-results state | `templates/index.html:334-363` | `home.css`; `home.js` visibility |
| Floating dock (view mode, filter, sort, batch nav, shuffle, refresh) | `templates/index.html:365-447` | `home.css`; `home.js` + `home-scatter.js` |
| Data assembly | `anibase/web/routes_pages.py:1016-1121` | `get_anime()`, `get_movies()`, `load_history_data()` |

Cache-busters currently in `templates/index.html`: `home.css?v=118` (line 8), `home-motion.js?v=9` (line 452), `home-scatter.js?v=29` (line 453), `home.js?v=1` (line 454).

## Findings (highest priority first)

### H1 — Movie watch progress is fabricated
- Location: `templates/index.html:321-328`; data source `anibase/web/helpers.py:942-971`.
- `get_movies()` computes `progress` but never exposes it; the template hardcodes `45` for every "watching" movie and `100` for completed. A movie at 5% or 88% always renders a half-full bar.
- Impact: misleading progress and completion state on Home; the same card can contradict the movie detail page.
- Fix direction: add `watch_progress_percent` (rounded/clamped) to the movie dict, then render `value="{{ movie.watch_progress_percent }}"`.
- Priority: **High**.

### H2 — Missing posters render as broken images
- Location: `anibase/web/api/library_routes.py:277-291` (returns empty `404`); `templates/index.html:180-188` and `:280-288` (no `onerror`); `static/js/home-scatter.js:1021-1026` (no `onerror`); `static/css/home.css` has no `.is-broken` rule.
- Home creates one `<img>` per anime/movie and one per scatter card. If the poster cache and AniList lookup both miss, the browser shows a broken-image glyph. `AGENTS.md:51` explicitly requires an `onerror` / `.is-broken` poster fallback.
- Impact: visible breakage on any library entry without metadata; worse on first run, deleted metadata, or offline use.
- Fix direction: add a Home-safe fallback (`/static/img/arcana.jpg`) via `onerror`, set `.is-broken`, and style the placeholder with tokens in `home.css`; mirror the handler in `createPosterEntry()`.
- Priority: **High**.

### H3 — Poster route performs blocking network downloads during page render
- Location: `anibase/web/api/library_routes.py:287` → `anibase/metadata.py:1046-1077`.
- On a cache miss, `/poster/<name>` synchronously fetches AniList metadata, downloads the poster (15 s timeout), and may also download the banner. Home can request dozens of posters at once.
- Impact: first Home load after a library scan can stall on many parallel 15-second requests, consume threads, and delay image paint.
- Fix direction: return the local placeholder immediately and warm the cache asynchronously (reuse `_schedule_metadata_refresh` or a bounded worker), or add a short per-request budget. Do not change the URL contract.
- Priority: **High** (performance/availability), pending measurement in a real first-run scenario.

### H4 — Mobile hero backdrop collapses to zero height (found during browser verification)
- Location: `static/css/home.css:2209-2212` (the `max-width: 860px` override set `height:auto` on the hero header while `.parallax__visuals`/`.parallax__layers` relied on percentage heights).
- At 768 px and below the header kept its `min-height: 500px` but the absolutely positioned layers resolved against a zero-height content box, so the banner image rendered at `height: 0` and the hero appeared solid black.
- Fix applied in Batch B: pin `.parallax__visuals` with `position:absolute; inset:0` inside the same media query. Measured backdrop height is 515 px at 768 px and 500 px viewports.
- Priority: **High** (mobile first paint).

### M1 — Hero slides are randomly reshuffled on every request
- Location: `anibase/web/routes_pages.py:1040-1047`.
- `random.sample()` runs per request, so a refresh can replace the entire hero. The preload at `templates/index.html:10` also points at a different image each time.
- Impact: no editorial consistency, unstable perceived performance/caching, and harder visual QA. Low-quality or poster-less titles can become slide 1.
- Fix direction: deterministic daily rotation/seed, or a small curated rule (e.g. recent + highest score), keeping the ≤5 limit.
- Resolution (11 December 2026): the approved behavior changed to random **per browser session**. A `home_hero_seed` session cookie (16 hex chars, `HttpOnly`, `SameSite=Lax`, no `max_age`) seeds `random.sample`, so refreshes and internal navigation keep the same five slides and a new browser session re-rolls them. `templates/index.html` still preloads slide 1, which now matches for the whole session.
- Priority: **Medium**.

### M2 — Continue Watching can point at no-longer-existing media
- Location: `anibase/web/routes_pages.py:1055-1107`; history loading in `anibase/watch.py:65-105`.
- The loop trusts every history row and builds a player/banner URL. Rows for deleted, moved, or renamed anime/movies are still shown.
- Impact: dead resume cards, 404 thumbnails, and player errors after library changes.
- Fix direction: validate against the current library/movie set (or check file existence for movies) before appending; keep the six newest valid entries.
- Priority: **Medium**.

### M3 — Database failure is presented as an empty library
- Location: `anibase/web/helpers.py:872-874`; `anibase/web/routes_pages.py:1025-1026`.
- `get_anime()` logs the SQLite error and returns `[]`; `library_is_empty` then becomes true and Home shows "Add your anime folder".
- Impact: a transient/corrupt DB looks like data loss and sends the user to setup instead of showing a retryable error.
- Fix direction: distinguish "query failed" from "zero rows" (return a status/exception to `index()`), render a non-destructive error/retry state, and keep the existing empty-library state only for a successful empty result.
- Priority: **Medium**.

### M4 — Resume removal fails silently, including `ok:false`
- Location: `static/js/home.js:386-405`; `anibase/web/api/tracking_routes.py:591-592`.
- The endpoint returns HTTP 200 with `{ok: false}` when nothing was removed. The client only removes the card when `data.ok` is truthy and otherwise does nothing; network/HTTP errors only reach `console.error`. The button is restored, but the user gets no message.
- Impact: user believes removal worked or repeatedly clicks; no diagnostics in the UI.
- Fix direction: treat `ok:false` as an error, show a short inline/live-region message near the strip or reuse the dock status region, and keep the card on failure.
- Priority: **Medium**.

### M5 — Filter and sort controls do not expose selection state correctly
- Location: `templates/index.html:385-399` and `:413-419`; `static/js/home.js:176-199, 245-264`.
- Release/watch chips have no `aria-pressed` and are not grouped with a label. The sort popover declares `role="listbox"` but its options are plain buttons without roving focus/`aria-activedescendant`; only `aria-selected` is toggled.
- Impact: screen-reader users cannot tell which filters are active, and the listbox semantics promise keyboard behavior the code does not implement.
- Fix direction: add `aria-pressed` to chips and keep it in sync; either implement listbox keyboard semantics or drop `role="listbox"`/`role="option"` in favor of a labeled group of buttons.
- Priority: **Medium**.

### M6 — The document has no language declaration
- Location: `templates/base.html:2`.
- `<html>` has no `lang`. Titles and metadata mix English UI with Japanese/romaji names.
- Impact: screen readers use the wrong pronunciation rules; WCAG 3.1.1 failure. This is global, not Home-only.
- Fix direction: add `lang="en"` (UI language) and use `lang="ja"` on Japanese title spans only where needed.
- Priority: **Medium**.

### M7 — Home CSS hardcodes accent and semantic colors
- Location: `static/css/home.css:1302, 1308, 1626` (`rgba(56, 189, 248, …)`), `:2091-2092` (`rgba(239, 68, 68, …)`), `:1134` (`rgba(34, 197, 94, …)`).
- These bypass `--home-accent`, `--v2-accent`, and theme tokens. The completed-badge glow stays blue on Green/Orange/Rose; the remove hover stays red regardless of token strategy.
- Impact: four-theme parity breakage and a strict-token-rule violation (`AGENTS.md:35`).
- Fix direction: replace with `color-mix(in srgb, var(--home-accent) … )`, `var(--home-completed-dot)`, and a semantic danger token; do not invent new tokens.
- Priority: **Medium**.

### M8 — Scatter stage uses fixed pixel heights across breakpoints
- Location: `static/css/home.css:2161-2165` (760 px), `:2238-2241` (820 px), `:2266-2269` (880 px).
- The stage grows as the viewport narrows even when the batch has fewer cards, and does not account for short/landscape viewports.
- Impact: large empty gaps, unnecessary scrolling, possible overlap with the dock or following content at unusual aspect ratios.
- Fix direction: verify in browser first; then replace with a content-aware `min-height`/`clamp()` or let the stage size from the computed scatter bounding box without changing the visual composition.
- Priority: **Medium** (visual; requires screenshots).

### M9 — `status` query parameter and chip counts are inconsistent
- Location: `anibase/web/routes_pages.py:1017-1038`; `templates/index.html:386-388`; `static/js/home.js:35, 154`.
- Any `?status=` value is accepted; unknown values simply leave no chip active and silently fall back to `ALL` in JS. `all_count` includes movies, while `releasing_count`/`finished_count` count anime only, so the arithmetic in the chips does not add up.
- Impact: confusing counts and silently ignored deep links/bookmarks.
- Fix direction: validate to `ALL|RELEASING|FINISHED` and normalize; either include movies in the release counts under an explicit `MOVIE` bucket or label the counts as anime-only.
- Priority: **Medium**.

### L1 — Motion reveal targets no longer exist
- Location: `static/js/home-motion.js:19`.
- `.resume-section-head`, `.collection-top`, and `.collection-toolbar` do not exist in `index.html`; the reveal loop and observer are dead code.
- Impact: intended section entrance animation never runs; unnecessary observer setup/maintenance.
- Fix direction: point at stable Home selectors (`.home-resume-band`, `.collection-section`) or remove the block.
- Priority: **Low**.

### L2 — Dead `#animeSearch` references
- Location: `static/js/home-scatter.js:21, 1383`.
- No `#animeSearch` element exists on Home (only the spotlight's own topbar search uses that id). `searchVal` is always empty.
- Impact: dock visibility never reacts to search; dead branch and misleading code.
- Fix direction: remove the reference or wire it to the actual spotlight trigger if search-aware dock behavior is desired.
- Priority: **Low**.

### L3 — Pagination and filtered-count changes are not announced
- Location: `templates/index.html:403` and `:425`; updates in `static/js/home-scatter.js:988-1001`.
- `#homeScatterPage` and `#homeScatterCounter` change visually but have no `aria-live`; filter chip state is also visual-only.
- Impact: screen-reader users do not learn that the batch changed or how many titles remain.
- Fix direction: add `aria-live="polite"` (or a dedicated visually hidden status) and update it when page/filter state changes.
- Priority: **Low**.

### L4 — "Watch Now" does not start playback
- Location: `templates/index.html:74-80`.
- When there is no resume entry, the primary CTA says "Watch Now" but links to the anime detail page, not the player.
- Impact: label/action mismatch; users expect playback.
- Fix direction: rename to "View Details" (lowest risk) or resolve the first episode and link to the player.
- Priority: **Low**.

### L5 — Neutral hardcoded colors remain throughout Home CSS
- Location: `static/css/home.css` (111 hex/rgba occurrences; dominant values are `rgba(255,255,255,…)` ×39, `rgba(4,6,7,…)` ×26, `rgba(0,0,0,…)` ×21).
- Most are shadows, overlays, and hairlines rather than accent colors. They drift from `--v2-glass-border`/`--v2-surface` and make theme tuning manual.
- Impact: maintainability and subtle divergence between Home and the rest of v2.
- Fix direction: consolidate only where an existing token has the same intent; do not mass-replace decorative shadows without visual review.
- Priority: **Low**.

### L6 — Hero autoplay has no explicit pause control
- Location: `static/js/home-motion.js:140-221`.
- Autoplay pauses on hover, focus, out-of-view, hidden tab, and reduced motion, but touch users have no persistent pause mechanism.
- Impact: potential WCAG 2.2.2 concern for auto-advancing content.
- Fix direction: add a small pause/play control to the pagination group, or confirm the rotating content qualifies as an exception.
- Priority: **Low**.

## Test coverage: current state and gaps

### Relevant existing coverage

| Test | Home relevance | Current result |
|---|---|---|
| `tests/test_image_lcp_cls.py::test_index_template_lcp_and_cls` | Hero preload, dimensions, grid image attrs | PASS |
| `tests/test_seo_meta.py` (all) | Base/index meta, h1 presence | PASS |
| `tests/test_caching_compression.py::test_html_response_*` | Home HTML gzip/cache | PASS |
| `tests/test_spotlight.py::test_spotlight_templates_and_assets_integrated` | Fetches `/` + asset list | PASS after import repair |
| `tests/test_movie_player.py::test_global_persistent_mini_player_in_base_pages` | Fetches `/` + asset list | PASS after import repair |
| `tests/test_image_lcp_cls.py::test_airing_countdown_paused_on_visibility_hidden` | Countdown visibility logic | PASS after reading `static/js/home.js` |
| `tests/test_image_lcp_cls.py::test_style_css_optimizations` | Partly Home CSS | FAIL on stale `core.css` font path; Home assertions pass (pre-existing) |

Pre-existing failures outside Home scope (do not silently “fix” as part of this plan): `test_anime_detail_template_lcp_and_cls`, `test_movies_template_lcp_and_cls`, `test_anime_detail_template_no_random_cache_buster`, plus the stale copy/import assertions in `test_watch_history`, `test_samehadaku`, and the `test_desktop` import (`build_arch_linux`).

### Gaps

1. No route-level test for `index()` data assembly: featured-slide limit/order, continue-watching filtering and six-item cap, movie fields, status counts.
2. No test that movie progress is data-driven (H1 would regress undetected).
3. No test for poster fallback markup/`.is-broken` behavior (H2).
4. No JS behavior tests for filter, sort, pagination, dock visibility, refresh, or resume removal (M4/M5/L2/L3).
5. No accessibility assertions for `lang`, chip state, live regions, or popover semantics (M5/M6/L3).
6. No first-run performance test for poster cache misses (H3).
7. Test harness drift: two Home smoke tests import `build_arch_linux` from the repo root although it now lives in `scripts/`; the countdown test still assumes inline template JS.

### Proposed verification additions

- New `tests/test_home.py`:
  - `GET /` returns 200 and renders hero/resume/collection/dock anchors.
  - `featured_slides` length ≤ 5 and stable under a fixed seed/clock.
  - Continue-watching: skip `last_seconds <= 0`, sort by `updated_at`, cap at 6, drop stale media.
  - `get_movies()` exposes clamped `watch_progress_percent`; template uses it.
  - Invalid `?status=` normalizes to `ALL`; counts match the chips.
- Template contract assertions: movie progress uses the field; poster `<img>` has `onerror`; `<html lang=...>` exists; filter chips have `aria-pressed`.
- Repair `tests/test_spotlight.py:54` and `tests/test_movie_player.py:104` to import `scripts.build_arch_linux`.
- Update `tests/test_image_lcp_cls.py:140-146` to read the visibility logic from `static/js/home.js`.
- Manual browser matrix: 1440, 1280, 1024, 768, 390 px; all four themes; reduced motion; keyboard-only; empty library; one anime; 100+ anime; missing posters; stale history.

## Implementation batches

Each batch is intended to be reviewable and revertible on its own. Do not start a later batch until the previous batch’s verification passes.

### Batch A — Tokens, static accessibility, poster fallback CSS/markup (low risk)

**Goal:** remove theme-breaking literals and make static Home semantics correct without changing layout or behavior.

**Changes:**
- Tokenize `home.css:1302, 1308, 1626` (completed-badge glow/border), `:2091-2092` (remove hover), `:1134` (ambient gradient) using `--home-accent*`, `--home-completed-dot`, and `color-mix()`.
- Add a Home `.is-broken` poster placeholder in `home.css` (token-based background/ink, no layout shift).
- Add `onerror` fallback attributes to the anime and movie poster `<img>` tags in `templates/index.html:180-188, 280-288` (prefer a shared tiny helper or inline `this.onerror=null;this.src=...;this.classList.add('is-broken')` consistent with `anime.html`).
- Add `lang="en"` to `templates/base.html:2`.
- Add static `aria-pressed` values to release/watch chips (`index.html:386-399`) and `aria-live="polite"` to `#homeScatterCounter`/`#homeScatterPage`.
- Add a label/group wrapper for the chip groups; add `aria-controls` on filter/sort triggers if not already implied.

**Files:** `static/css/home.css`, `templates/index.html`, `templates/base.html`.

**Risk:** Low. No structural/layout changes; aria attributes are additive. `lang` is global and may surface unrelated screen-reader behavior, so verify one non-Home page.

**Verification:**
- CSS brace balance; diff shows no new raw accent literals.
- Four-theme screenshots of completed badge, remove hover, ambient glow.
- `python -m unittest tests.test_image_lcp_cls.ImageLcpClsTestCase.test_index_template_lcp_and_cls tests.test_seo_meta` (Home-related assertions).
- Keyboard/screen-reader spot check of hero + chips.

**Depends on:** nothing.
**Unblocks:** Batch C aria sync.

### Batch B — Responsive and copy polish (medium risk, visual)

**Goal:** remove fixed-height blank space and fix label/action mismatches without altering the locked composition.

**Changes:**
- Replace fixed scatter-stage heights (`home.css:2161-2165, 2238-2241, 2266-2269`) with content-aware `min-height`/`clamp()` after measuring the current bounding boxes at each breakpoint. Keep the visual scatter positions and card sizes unchanged.
- Change the non-resume hero CTA from "Watch Now" to "View Details" (`index.html:77`) unless playback is explicitly desired (see open questions).
- Remove or retarget the dead reveal selectors (`home-motion.js:19`) so no invisible animation setup remains.
- Optional: collapse neutral color literals that exactly match existing tokens (`L5`), one selector group at a time.

**Files:** `static/css/home.css`, `templates/index.html`, `static/js/home-motion.js`.

**Risk:** Medium. Fixed heights affect the scroll/dock threshold and scatter engine measurements; the CTA change is user-visible copy. Requires visual review.

**Verification:**
- Browser matrix at 1440/1280/1024/768/390 px, portrait and short landscape.
- Confirm no overlap between the last scatter row and the dock, no clipped cards, and no new large gaps.
- Compare dock show/hide thresholds (`home-scatter.js:1380-1396`) before/after.
- `node --check static/js/home-motion.js`.

**Depends on:** Batch A (theme tokens stable before screenshots).
**Unblocks:** none.

### Batch C — Home frontend behavior (medium risk, JS)

**Goal:** make failure states visible, keep ARIA state in sync, and remove dead branches.

**Changes:**
- `home.js:386-405`: treat `data.ok === false` as an error; show a non-blocking message (reuse/extend `#homeRefreshStatus` or add a small live region near the resume band); keep the card and restore the button on failure.
- `home.js:176-199, 245-264`: sync `aria-pressed` for chips; align sort semantics with the chosen listbox design.
- `home-scatter.js:1021-1026`: add the same `onerror`/`.is-broken` fallback for dynamically created posters.
- `home-scatter.js:21, 1383`: remove the dead `#animeSearch` branch (or wire it to the spotlight trigger if desired).
- `home-scatter.js:988-1001`: update the live region text on page/filter changes (static markup added in Batch A).
- Render `movie.watch_progress_percent` in `index.html:321-328` **after** Batch D exposes the field; remove the hardcoded `45`.
- Optional: add a hero pause/play button (`home-motion.js`) if approved.

**Files:** `static/js/home.js`, `static/js/home-scatter.js`, `templates/index.html`, `static/css/home.css` (only if new status styling is needed).

**Risk:** Medium. Touches event handling and announcements; no layout changes.

**Verification:**
- `node --check static/js/home.js static/js/home-scatter.js static/js/home-motion.js`.
- Manual: remove a resume card with success, simulated 200/`ok:false`, and network error; confirm card retention + visible message.
- Manual: filter/sort/pagination via keyboard and screen reader; confirm announcements.
- Simulated missing poster in scatter and grid.
- Bump touched cache-busters in `templates/index.html:452-454`.

**Depends on:** Batch A (aria markup); Batch D1 for movie progress.
**Unblocks:** none.

### Batch D — Backend and data contract (high impact)

**Goal:** make Home data truthful, stable, and resilient without changing the page structure.

**D1 — Movie progress contract**
- `helpers.py:942-971`: compute `watch_progress_percent = max(0, min(100, round(progress)))` (and expose `watched` if useful); add it to each movie dict.
- Add unit tests for 0%, mid-progress, ≥90%, and invalid values.
- Consumer rendering is Batch C.

**D2 — Session-seeded featured slides**
- `routes_pages.py:1044-1060`: seed `random.sample` from a `home_hero_seed` session cookie, generating a new 16-hex seed only when the cookie is missing or malformed; keep `≤5` and skip entries without a usable banner/poster if possible.
- Test: the same cookie returns identical slide order; distinct seeds produce at least two different orders; the sample stays a unique subset of the library.

**D3 — Continue Watching validity**
- `routes_pages.py:1055-1107`: build a valid-name/file set from `anime_list`/`home_movies`; skip stale rows; keep newest valid six.
- Test: stale anime row and missing movie file are excluded; ordering remains `updated_at` descending.

**D4 — Distinguish DB failure from an empty library**
- `helpers.py:872-874`: return a failure marker/raise a typed error instead of `[]`; `routes_pages.py:1022-1026` renders a retryable error state rather than "Add your anime folder".
- Keep the successful-empty state unchanged.

**D5 — Validate `status` and align counts**
- `routes_pages.py:1017-1038`: normalize `status` to `ALL|RELEASING|FINISHED`; decide and document whether movie counts belong in release buckets; make chip totals consistent.
- Test: `?status=RELEASING`, `?status=finished`, `?status=garbage`, and no parameter.

**D6 — Non-blocking poster route**
- `library_routes.py:277-291`: return the local placeholder immediately on a cache miss and warm the cache asynchronously with bounded concurrency; keep the 404/traversal guards.
- Measure first-run Home TTFB/image completion before/after.

**Files:** `anibase/web/helpers.py`, `anibase/web/routes_pages.py`, `anibase/web/api/library_routes.py`, `anibase/watch.py` (only if validity helpers are added), plus tests.

**Risk:** High for D6 (threading/network behavior) and D4 (new error state); medium for D1–D3/D5. D6 should ship behind measurement and be easy to revert.

**Verification:**
- `python -m unittest tests.test_watch_history tests.test_caching_compression tests.test_spotlight tests.test_movie_player` (after Batch E import repair).
- New `tests/test_home.py` cases above.
- Manual: empty library, DB query failure (mock), stale history, missing poster, 100+ titles.
- Record first-load timing and server logs for D6.

**Depends on:** none for D1–D5; D6 independent.
**Unblocks:** Batch C movie progress rendering.

### Batch E — Tests, harness, and regression guards (final)

**Goal:** make the Home contract enforceable and leave the suite honest.

**Changes:**
- Add `tests/test_home.py` (route/data/template contract cases described above).
- Repair stale imports: `tests/test_spotlight.py:54`, `tests/test_movie_player.py:104` → `from scripts.build_arch_linux import REQUIRED_ASSETS`.
- Update `tests/test_image_lcp_cls.py:140-146` to assert the visibility logic in `static/js/home.js` rather than `index.html`.
- Optionally triage the unrelated pre-existing failures listed above only if the user approves expanding scope.
- Add assertions for: no hardcoded movie progress, poster `onerror`, `lang`, chip `aria-pressed`, and cache-buster format.

**Files:** `tests/test_home.py` (new), `tests/test_spotlight.py`, `tests/test_movie_player.py`, `tests/test_image_lcp_cls.py`.

**Risk:** Low to medium (test-only). Fixing unrelated assertions could expose real regressions; keep those separate.

**Verification:**
- Run the new Home tests plus `tests.test_image_lcp_cls`, `tests.test_seo_meta`, `tests.test_caching_compression`, `tests.test_spotlight`, `tests.test_movie_player`, `tests.test_watch_history`.
- Run the full suite and report remaining failures with a clear “pre-existing/unrelated” label.

**Depends on:** Batches A–D.
**Unblocks:** final approval/merge.

## Dependency order summary

```
A (tokens/static a11y/fallback CSS)
├─> B (responsive/copy)
└─> C (frontend behavior) <─ D1 (movie progress field)
D (backend contract) ── D1 ──> C
E (tests) after A + B + C + D
```

## Cache-buster plan

Bump only the files actually changed, keeping the existing `v='N'` pattern:

- `home.css`: `118 → 119` (Batch A/B)
- `home-motion.js`: `9 → 10` (Batch B, if touched)
- `home-scatter.js`: `29 → 30` (Batch C)
- `home.js`: `1 → 2` (Batch C)

`templates/base.html` is not versioned; its `lang` change ships with the template deploy.

## Open questions (need decisions before implementation)

1. **Hero CTA intent:** Should "Watch Now" start the first episode, or is the detail page the intended destination? If detail, approve the copy change to "View Details".
2. **Hero selection:** Is deterministic daily rotation acceptable, or should slides be manually curated/ranked (recently updated, highest score, airing)? — **Answered:** random per browser session (stable across refreshes, new set when the session ends).
3. **Continue Watching stale rows:** Drop them silently, or show a disabled/“missing file” state? Dropping is simpler; showing is more transparent.
4. **Language declaration:** Confirm `lang="en"` is correct for the UI, with `lang="ja"` only on Japanese titles.
5. **Movie progress source:** Confirm `episode_status.progress` is already 0–100 (not seconds) and that the 90% completion threshold should remain.
6. **Neutral colors:** Are white/black overlay/shadow literals acceptable exceptions, or should they be fully tokenized in this pass?
7. **Filter persistence:** Should filter/sort survive reloads (URL or `localStorage`), or reset to defaults?
8. **Poster strategy:** Is an immediate placeholder + async warm acceptable for first-run users, or must the first poster request block until available?
9. **Test scope:** Approve repairing the two stale `build_arch_linux` imports and the countdown test in this Home plan, or split them into a separate tooling task?
10. **Autoplay control:** Is an explicit pause/play control required for the hero slider?

## Approval gate

The plan was approved with the decisions above and the execution order A → D → C → B → E. Implementation is complete except for the deferred M8 height change. The remaining step is a review pass over the diff and the four-theme/browser matrix, then commit. Open questions below are retained as the decision record.
