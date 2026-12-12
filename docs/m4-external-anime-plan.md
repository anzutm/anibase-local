---
status: completed
---

# External Anime Surface Audit & Redesign Plan

Date: 12 December 2026
Status: `implemented` — verified & locked in `AGENTS.md` (Batch A → B → C → D → E, Revisions R1 → R7)
Surface: External Anime (`/anime/external/<int:anilist_id>`, `/anime/external/mal/<int:mal_id>`) — `templates/external_anime.html`, `static/css/external-anime.css` (full rewrite from scratch), `static/js/external-anime.js` (new, extracted from inline `<script>`)
Related Error Surface: `templates/external_anime_error.html` (Locked v2 surface via `static/css/anime-not-found.css` — audited below, kept intact except optional minor copy/reload note)
Backend: `anibase/web/routes_pages.py` (`external_anime_detail()`), `anibase/metadata.py` (`get_cached_external_anime_info()`, `fetch_external_anime_metadata()`), `anibase/integrations/mal.py` / `anibase/metadata.py` (season-aware local library matching)
Tests & Build: `tests/test_external_anime.py`, `tests/test_seo_meta.py`, `scripts/build_arch_linux.py` (`REQUIRED_ASSETS`)

## Scope and Design Decisions

- **Full CSS rewrite:** All 1,442 lines of `static/css/external-anime.css` will be deleted and written cleanly from scratch using 100% `--v2-*` and `--v2-modal-*` tokens (`static/css/core.css`).
- **Visual alignment (reusing Locked v2 surfaces):**
  - **Global Shell (`base.html`, `topbar.css`):** Override `{% block topbar_brand %}` with the unified `< Back` pill (`14×14` chevron `<polyline points="15 18 9 12 15 6">`, `stroke-width="2.2"`) replacing the top-left `AniBase` logo pill — eliminating the duplicate v1 `.ext-nav-bar` below the topbar (per `AGENTS.md` §3). Remove `support-page` from `body_class` (and stop loading legacy `support-pages.css` for `external_anime_detail`).
  - **Anime & Movie Detail (`anime-redesign.css`, `movie-detail.css`, `anime-hero-motion.js`):** Full-bleed cinematic hero banner with **rAF `translate3d` parallax** (`AGENTS.md` §3 explicitly includes External Anime for hero parallax), bottom/left dark gradient scrim (`--v2-canvas`), crisp 2:3 poster on the right (like Movie Detail), status indicator (`•` micro-dot ONLY when actively airing/releasing), metadata row, genres, 1 solid `var(--v2-ink)` primary CTA + compact secondary actions, and 3-column Character ↔ Voice Actor cast rows.
  - **Movies (`movies-redesign.css`), MAL Profile (`mal-profile.css`), Settings (`settings.css`):** Full-width hairline-divided stat/facts strip (`tabular-nums`) replacing the v1 boxed left sidebar (`.ext-details-card`).
  - **Studio (`studio-redesign.css`) & MAL Profile (`mal-profile.css`):** Borderless 2:3 poster grid for `Relations` and `Similar Anime`, with plain `var(--v2-accent-bright)` `In Library` text and `★ X.X` accent scores below posters instead of corner badge spam.
- **Anti-slop filter (`design-taste-frontend` + `AGENTS.md`):** No `.ext-ambient-glow` radial blob, no `style="--accent-color: ..."`, no `ANIBASE DISCOVERY` branding eyebrow, no pill spam on posters (`.ext-poster-badge`, `.ext-badge-external`), no box-in-box sidebar cards, no `window.alert()` clipboard fallback, no raw `TV_SHORT`/`FINISHED`/`MOVIE` uppercase strings, no inline `onerror="..."`.

---

## 1. Pre-Deletion Inventory (`external-anime.css` & `external_anime.html`)

### 1.1 Cross-File / Cross-Page Selector Check

Verified via repo-wide grep across `templates/`, `static/css/`, `static/js/`, `anibase/`, and `tests/`:

- **Zero selectors from `static/css/external-anime.css` are used by any other page.** (`templates/studio.html` uses `.st-ext-link`, which is unrelated and lives in `studio-redesign.css`.)
- `templates/external_anime_error.html` does **not** load `external-anime.css`; it already uses v2 `static/css/anime-not-found.css` and is listed under Locked v2 Error Pages in `AGENTS.md`.
- Only `templates/external_anime.html` loads `static/css/external-anime.css`. Deleting and rewriting `external-anime.css` has **zero blast radius** on other surfaces.

### 1.2 Current `external-anime.css` & `external_anime.html` v1 Debt Summary

- **1,442 lines** of legacy CSS in `static/css/external-anime.css`.
- **11 legacy v1 token references** (`--bg`, `--bg2`, `--card`, `--border`, `--text`, `--text-secondary`, `--primary`, `--primary-hover`, `--cyan`, `--surface-glass`).
- **35+ hardcoded hex colors** (`#ffffff` ×14, `#080b12` ×6, `#f8fafc` ×3, `#64748b` ×3, `#fbbf24`, `#e2e8f0`, `#34d399`, `#0f172a`, `#080c15`, `#fcd34d`, `#f1f5f9`, `#cbd5e1`).
- **18 `backdrop-filter` declarations** (high risk of nested Backdrop Root failures and GPU overhead).
- **42 lines of inline `<script>`** in `templates/external_anime.html` (L450–491) with hardcoded `#34d399` inline `style=` and `window.alert()` fallback.
- **5 inline HTML event/style attributes:** `style="--accent-color: ..."` (L17) and 4× `onerror="this.src='/static/img/arcana.jpg'; this.onerror=null;"` (L48, L329, L378, L423).
- Legacy `support-page` body class (`base.html:82` loads `support-pages.css`).

### 1.3 IDs, Classes, Data Attributes, Routes & Test Contracts

| Hook / Contract | Referenced By | Must Preserve? | Notes |
| --- | --- | --- | --- |
| Routes `/anime/external/<int:anilist_id>` & `/anime/external/mal/<int:mal_id>` (`external_anime_detail`) | `studio.html`, `seiyuu.html`, `mal.py`, `routes_pages.py`, `test_external_anime.py` | **Yes** | Primary entry points from Studio, Seiyuu, MAL Profile, and self-relations. |
| `return_to` query param & `return_label` (`Back to Wit Studio`, `Back to MAPPA`, `href="/"`) | `test_external_anime.py:112,146,152,153` | **Yes** | Move `<a href="{{ return_to }}">...{{ return_label }}</a>` into `{% block topbar_brand %}` using the v2 `< Back` pill. |
| `[data-samehadaku-trigger]`, `data-anime-title`, `data-query` + `samehadaku-downloader.js` | `static/js/samehadaku-downloader.js` | **Yes** | Powers the `Download Episodes` button opening the Locked v2 Download Hub modal. |
| `#extCopyTitleBtn` + `data-title` | Inline JS L452 | **Yes** | Move handler to `static/js/external-anime.js`; replace `alert()` with inline status state. |
| `.ext-tab-btn[data-ext-tab]` & `.ext-tab-panel[data-ext-panel]` | Inline JS L475–489 | **Optional** | Keep clean tab hooks OR flatten into borderless editorial sections (see §4.1 — flattening into borderless sections matches `Anime Detail` and avoids hiding Cast/Relations behind clicks; keep headings `#synopsisHeading`, `#trailerHeading`, `#charactersHeading`, `#relationsHeading`, `#recsHeading`). |
| `{% block meta_description %}` & `<h1>` | `test_seo_meta.py:65` | **Yes** | Required SEO contract (also add `external_anime.html` to `test_key_pages_have_h1_headings` in Batch E). |
| Test-asserted strings in `tests/test_external_anime.py` | L105–136, L152–153 | **Yes** | Asserts `"Attack on Titan"`, `"Wit Studio"`, `"Eren Jaeger"`, `"https://example.com/eren.jpg"`, `"Yuki Kaji"`, `"Attack on Titan Season 2"`, `"Kabaneri of the Iron Fortress"`, `"Back to Wit Studio"`, `"Back to MAPPA"`, `"In Local Library"`, `"Open &amp; Watch in Library"`, `"Anime Information Not Found"`. |

### 1.4 Reusable v2 Patterns vs New External-Anime Components

| Component | Reuse Pattern From | Implementation Approach |
| --- | --- | --- |
| Topbar `< Back` pill replacing `AniBase` logo | `anime.html`, `seiyuu.html`, `studio.html` (`{% block topbar_brand %}`) | Unified `14×14` left chevron (`stroke-width="2.2"`) + `{{ return_label }}`, zero stacked pills top-left. |
| Cinematic hero with rAF parallax + 2:3 right poster | `anime.html` + `movie-detail.css` + `anime-hero-motion.js` | Full-bleed backdrop (`anime.banner` or blurred `anime.poster`), deep `--v2-canvas` gradient scrim, parallax `translate3d` in `static/js/external-anime.js` (honoring `prefers-reduced-motion`), 2:3 poster on desktop right. |
| Full-width metadata facts strip | `movies-redesign.css` (`.movies-archive-strip`), `mal-profile.css` (`.mal-stat-strip`) | Single hairline-bordered horizontal strip (`Format`, `Episodes`, `Duration`, `Season`, `Studio`, `Popularity`, `Dates`) with `tabular-nums` — replaces the boxed `.ext-details-card` left sidebar. |
| 3-column Character ↔ Voice Actor grid | `anime-redesign.css` (Cast section in `anime.html`) | Clean horizontal pair rows (character portrait + name + role left, voice actor name + portrait right linking to `/seiyuu/<va_id>`), no nested `.ext-va-box` cards. |
| Borderless 2:3 poster grids (`Relations`, `Similar`) | `studio-redesign.css` (`.st-grid`), `mal-profile.css` (`.mal-anime-grid`) | `repeat(auto-fill, minmax(172px, 1fr))` (`align-items: stretch`), pure 2:3 poster (`contain: layout paint`, `.is-broken` fallback), relation type/format/score below poster, plain `var(--v2-accent-bright)` `In Library` indicator. |
| Editorial footer colophon | `movies.html`, `mal_profile.html` | `AniBase · External` + `Back to top ↑` button honoring `prefers-reduced-motion`. |
| **New (External-Anime specific)** | — | **1) Airing Countdown Strip:** compact inline live status line (`•` live micro-dot + `Episode X airs in Y`) shown only when `anime.next_airing` is present.<br>**2) Expandable Synopsis & Compact External Links:** `Read more` toggle (like `anime.html`) + clean ghost links (`Copy Title`, `AniList ↗`, `MyAnimeList ↗`, plus subtle `Nyaa ↗` only when not in library).<br>**3) Responsive 16:9 Trailer Embed:** clean borderless frame with `aspect-ratio: 16/9` and `loading="lazy"`. |

---

## 2. Complete UI States Matrix

| State | Current Behavior | Gaps / Bugs Found | Target v2 Behavior |
| --- | --- | --- | --- |
| **1. Outside Local Library (default discovery state)** | `.ext-status-pill` says `Discovery Catalog · Outside Local Library`; hero shows `Download Episodes` + 5 secondary buttons (`Copy Title`, `AniList`, `MyAnimeList`, `Nyaa`, `Google`). | Action bar overcrowded (6 buttons); `Google ↗` is filler; `Outside Local Library` pill sits in a duplicate nav bar below topbar. | Primary CTA: solid `var(--v2-ink)` **`Download Episodes`** (`[data-samehadaku-trigger]`). Secondary ghost buttons: `Copy Title`, `AniList ↗`, `MyAnimeList ↗`, `Nyaa ↗` (compact, no `Google ↗` filler). Quiet status text `Outside Library` in hero eyebrow/meta. |
| **2. Matched in Local Library (`local_match` present)** | `.ext-status-pill` says `In Local Library · <name>`; hero primary button is `.ext-btn-glow` (`Open & Watch in Library`). | Backend matching ignores `mal_id`/`anilist_id` and multi-season subfolders (`Season 2`/`3`), so Season 3 misses local match! Glow button uses v1 gradients. | Backend matches by per-season `mal_id` → `anilist_id` → season-normalized title (reusing M3 matching logic); hero shows `In Local Library` accent tag + solid `var(--v2-ink)` primary CTA **`Open & Watch in Library`** linking directly to `/anime/<name>` (or `?season=<season>`). |
| **3. Returning from MAL Profile / Schedule / Movies** | `external_anime_detail()` only whitelists `/studio/`, `/seiyuu/`, `/anime/`, `/`. | Clicking `Anime Info` from `/profile` or `/schedule` drops `return_to` and falls back to `Back to Library` (`/`). | Whitelist `/profile`, `/mal/profile`, `/schedule`, and `/movies` in `return_to` validation with accurate labels (`Back to Profile`, `Back to Schedule`, `Back to Movies`). |
| **4. Missing Banner / Missing Poster / Missing Synopsis / No Trailer / No Cast / No Relations** | Missing banner blurs poster; missing synopsis shows `No synopsis description available for this anime.`; empty cast/relations hide tabs; broken images use inline `onerror=`. | Inline `onerror` violates `AGENTS.md` §4; missing `episodes`/`duration` renders `"Unknown Ep"` / `"Unknown mins"`. | Omit unknown numeric facts (`—` or skip empty `Duration`/`Episodes` instead of `"Unknown mins"`); JS error listeners toggle `.is-broken` on poster/avatar frames; hide empty sections cleanly (Synopsis shows `"No synopsis available."` only when missing). |
| **5. Currently Airing (`anime.next_airing` present)** | `.ext-airing-alert` box with pulsing dot inside hero. | Heavy bordered box inside hero. | Clean inline live status row with genuine live micro-dot (`•` in `var(--v2-accent)`): `Episode X airs in 3d 5h`. |
| **6. Loading / Copy Title Feedback** | Copy button injects `<span style="color:#34d399;">Title Copied!</span>` via `innerHTML` and falls back to `window.alert()`. | Hardcoded `#34d399` inline style + blocking `alert()` + exclamation mark. | Toggle `.is-copied` class on `#extCopyTitleBtn` (`Copied` text + checkmark SVG, reverted after 2s); if clipboard API fails, fall back silently via temporary textarea selection or inline notice (never `alert()`). |
| **7. Error / Not Found (HTTP 404 — `external_anime_error.html`)** | Locked v2 `v2-error-shell` card (`Anime Information Not Found`, `Try Again`, `< Back`). | `href="javascript:location.reload()"` on `Try Again`, and copy hardcodes `"from AniList"` even when opened via `/anime/external/mal/<id>`. | Keep `external_anime_error.html` untouched as Locked v2 unless user explicitly opts in to swap `javascript:location.reload()` → `href="{{ request.full_path }}"` and `"from metadata provider"`. |

---

## 3. Copy & Microcopy Audit (`templates/external_anime.html` & `external_anime_error.html`)

| Location | Current Copy | Issue | Proposed Replacement |
| --- | --- | --- | --- |
| L3 (`<title>`) | `{{ anime.title or anime.name }} - AniBase Discovery` | Marketing label `Discovery`. | `{{ anime.title or anime.name }} - AniBase` |
| L4 (`meta_description`) | `Discover ... details, cast, and airing schedule on AniBase.` | Marketing verb `Discover`. | `Synopsis, cast, and related titles for {{ anime.title or anime.name }} on AniBase.` |
| L30 (Status pill) | `Discovery Catalog · Outside Local Library` | Filler label `Discovery Catalog`. | `Outside Library` (or `In Local Library` when matched — keeps `test_external_anime.py:125`). |
| L49 (Poster badge) | `{{ anime.format or 'ANIME' }}` | Raw uppercase (`TV_SHORT`, `MOVIE`, `ANIME`) overlaid on poster. | Remove badge from poster; render normalized format (`TV`, `TV Short`, `Movie`, `OVA`, `ONA`, `Special`) in hero metadata line & Facts strip. |
| L55–61 (Eyebrow) | `ANIBASE DISCOVERY • ANILIST #16498 • MAL #16498` | Branding filler + `•` bullet separator + raw ID noise. | Plain status + format eyebrow: e.g. `FINISHED · TV · 2013` (with `•` live dot ONLY when status is `Releasing`, matching `anime.html`!). |
| L80–81 (Score) | `8.5 / 10` | `/ 10` redundant with star format across all v2 pages. | `★ 8.5` (`var(--v2-accent-bright)`, `tabular-nums`, matching Home/Movies/Studio/MAL Profile). |
| L91 (Duration) | `{{ anime.duration }} min/ep` | Slightly cramped; inconsistent with `Anime Detail`. | `{{ anime.duration }} min` |
| L101 (Studio chip) | `Studio {{ anime.studio }} ↗` | Duplicates "Studio" for studios already named `"Wit Studio"` → `"Studio Wit Studio ↗"`! | `{{ anime.studio }} ↗` |
| L120 (Airing alert) | `Episode {{ ep }} airing soon: {{ countdown }}` | Verbose (`airing soon:`). | `Episode {{ ep }} airs in {{ countdown }}` |
| L133 (Local CTA) | `Open & Watch in Library` | **Asserted by `test_external_anime.py:126`** (`Open &amp; Watch in Library`). | **Keep exact text** `Open & Watch in Library`. |
| L168–169 (Action bar) | `Nyaa ↗`, `Google ↗` | `Google ↗` is filler and crowds hero to 6 buttons. | Remove `Google ↗`; keep `Nyaa ↗` as a compact ghost link when not in library. |
| L195 / L199 (Details) | `{{ anime.episodes or 'Unknown' }} Ep` / `{{ anime.duration or 'Unknown' }} mins` | Renders `"Unknown Ep"` and `"Unknown mins"` when missing! | Show `{{ anime.episodes }}` (or `—`), `{{ anime.duration }} min` (or `—`), never `"Unknown mins"`. |
| L247 (Tags heading) | `Tags & Themes` | Wordy. | `Themes` (or `Tags`). |
| L282 (Synopsis H2) | `Story Synopsis` | Redundant (`Story`). | `Synopsis` (matches `anime.html`). |
| L292 (Empty synopsis) | `No synopsis description available for this anime.` | Redundant (`synopsis description`). | `No synopsis available.` |
| L300 (Trailer H2) | `Official Trailer` | Marketing word `Official`. | `Trailer` |
| L320 / L352 (Cast) | `Characters & Voice Actors (Seiyuu)` / `Japanese VA` | Parenthetical jargon + cramped label. | Heading: `Cast` (with count badge, matching `anime.html`!). Sublabel: `Seiyuu` (matches `anime.html`). |
| L370 / L371 (Relations) | `Franchise Relations` / `{{ len }} Connected` | Verbose (`Franchise`, `Connected`). | `Relations` with `{{ len }}` count. |
| L382 (Relation badge) | `Catalog` | Meaningless badge on every non-local card. | Omit badge on external cards; show plain `In Library` (`var(--v2-accent-bright)`) only on owned relations. |
| L390 (Relation meta) | `• {{ rel.status }}` | Bullet `•` separator + raw uppercase status (`FINISHED`). | Symmetrical `·` separator (`margin: 0 5px`) + normalized status (`Finished`, `Releasing`). |
| L396 (Relation btn) | `Watch in Library` / `Anime Info` | Redundant button on card when card itself is clickable. | Make entire relation/recommendation card a clean clickable link (matching `anime.html` & `studio.html`), with subtle `In Library` accent text below poster. |
| L413 (Recs H2) | `Similar Anime & Recommendations` | Redundant double noun. | `More Like This` (matches `anime.html` & Movie Detail!). |
| L464 (JS copy feedback) | `Title Copied!` | Exclamation mark + inline color style. | `Copied` (styled via `.is-copied` CSS class). |
| `external_anime_error.html:16` | `Failed to load metadata for anime ID #X from AniList.` | Mentions AniList even for `/anime/external/mal/<id>` (Locked v2 surface — optional only). | Leave untouched unless explicitly requested. |

---

## 4. Proposed v2 Page Structure & Execution Batches

### 4.1 New Page Layout (Aligned with Anime Detail + Movie Detail + Studio)

```text
┌─────────────────────────────────────────────────────────────────────────┐
│ #anibaseTopbar: [ < Back to Studio/Profile/... ]       [nav] [search]   │
├─────────────────────────────────────────────────────────────────────────┤
│ 1. Full-Bleed Cinematic Hero (rAF translate3d parallax, dark scrim)     │
│    Left:                                                Right (2:3):    │
│      [• RELEASING] / FINISHED · TV · 2013               ┌─────────────┐ │
│      <h1>Attack on Titan</h1>                           │   Poster    │ │
│      Shingeki no Kyojin · 進撃の巨人                      │    (2:3)    │ │
│      ★ 8.5 · 25 Episodes · 24 min · Wit Studio ↗       └─────────────┘ │
│      Action · Fantasy · Drama                                           │
│      [• Episode 12 airs in 3d 5h] (only if airing)                      │
│      [ Open & Watch in Library ]  OR  [ Download Episodes ]             │
│      [ Copy Title ] [ AniList ↗ ] [ MyAnimeList ↗ ] [ Nyaa ↗ ]          │
├─────────────────────────────────────────────────────────────────────────┤
│ 2. Full-Width Facts Strip (hairline top/bottom, tabular-nums)           │
│    FORMAT   │ STATUS    │ EPISODES │ SEASON      │ POPULARITY │ DATES   │
│    TV       │ Finished  │ 25 · 24m │ Spring 2013 │ #500,000   │ 2013-04 │
├─────────────────────────────────────────────────────────────────────────┤
│ 3. Synopsis + Themes (borderless editorial reading block, max-w 820px)  │
│    Synopsis paragraphs + quiet inline theme chips                       │
├─────────────────────────────────────────────────────────────────────────┤
│ 4. Trailer (only if embed_url exists — clean 16:9 frame, max-w 860px)   │
├─────────────────────────────────────────────────────────────────────────┤
│ 5. Cast (3-column Character ↔ Seiyuu rows matching anime.html)          │
├─────────────────────────────────────────────────────────────────────────┤
│ 6. Relations (borderless 2:3 Studio-sized grid, In Library accent)      │
├─────────────────────────────────────────────────────────────────────────┤
│ 7. More Like This (borderless 2:3 Studio-sized grid, ★ score accent)    │
├─────────────────────────────────────────────────────────────────────────┤
│ 8. Footer Colophon: AniBase · External                [ Back to top ↑ ] │
└─────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Execution Batches (Ordered by Impact; Backend Isolated)

| Batch | Goal & Scope | Files Touched | Touches Backend / Contracts? | Risk |
| --- | --- | --- | --- | --- |
| **Batch A — Backend Return-To, Format Normalization & Season Matching** *(isolated backend batch)* | 1. Whitelist `/profile`, `/mal/profile`, `/schedule`, and `/movies` in `external_anime_detail()` `return_to` validation with accurate `return_label`s (`Back to Profile`, `Back to Schedule`, `Back to Movies`).<br>2. Normalize `anime.format`, `anime.status`, `rel.format`, `rel.status`, `rec.format`, `rec.status` before rendering (`TV_SHORT` → `TV Short`, `MOVIE` → `Movie`, `FINISHED` → `Finished`).<br>3. Upgrade local library matching for main anime + `relations` + `recommendations` to check per-season `mal_id`/`anilist_id` and season-normalized titles with `(season_num, part_num)` guard (reusing helpers from M3 so Season 3 matches Season 3 subfolder cleanly). | `anibase/web/routes_pages.py` | **Yes (Backend only)** — preserves all existing route paths, 404 handling, and `return_to` safety checks. | Low–Medium |
| **Batch B — Extract JS to `static/js/external-anime.js`** | Move inline `<script>` from `templates/external_anime.html` into `static/js/external-anime.js`:<br>- Hero backdrop rAF `translate3d` parallax (honoring `prefers-reduced-motion`).<br>- `#extCopyTitleBtn` clipboard copy with `.is-copied` class toggle & non-blocking fallback (zero `window.alert()`).<br>- Defensive `error` listeners on poster/avatar images toggling `.is-broken` (zero inline `onerror=`).<br>- `#extBackToTop` smooth scroll handler.<br>- Register `'static/js/external-anime.js'` in `scripts/build_arch_linux.py` `REQUIRED_ASSETS`. | `static/js/external-anime.js` (new), `templates/external_anime.html` (script tag), `scripts/build_arch_linux.py` | **No** | Low |
| **Batch C — Rebuild `templates/external_anime.html` (v2 Markup & Copy)** | Rewrite template cleanly to the v2 editorial structure above:<br>- Override `{% block topbar_brand %}` with unified `< Back` pill (`return_to`, `return_label`); delete duplicate `.ext-nav-bar`.<br>- Remove `support-page` from `body_class` (and drop `'external_anime_detail'` from `support-pages.css` guard in `base.html:82` — optional, check if needed).<br>- Remove `.ext-ambient-glow`, inline `style=`, inline `onerror=`, and boxed left sidebar.<br>- Implement Cinematic Hero, Full-Width Facts Strip, Synopsis + Themes, Trailer, 3-column Cast grid, Borderless 2:3 `Relations` & `More Like This` grids, and Footer Colophon.<br>- Keep all test-asserted strings (`In Local Library`, `Open &amp; Watch in Library`, `Back to ...`, character/VA/relation/rec names) and `[data-samehadaku-trigger]`. | `templates/external_anime.html` (and 1-line `support-pages.css` exclusion in `templates/base.html` only if approved) | **No** | Medium |
| **Batch D — Rewrite `static/css/external-anime.css` from Scratch (v2)** | Delete all 1,442 lines of `static/css/external-anime.css` and write a clean v2 stylesheet:<br>- 100% `--v2-*` & `--v2-modal-*` tokens (0 legacy tokens, 0 hardcoded accent/surface hex, 0 nested `backdrop-filter`).<br>- Flush-navbar `padding-inline: clamp(24px, 4.5vw, 64px)` outer shell.<br>- Full-bleed hero scrim matching `anime-redesign.css` / `movie-detail.css`, full-width Facts Strip, 3-column Cast grid, Studio-matched 2:3 grids (`minmax(172px, 1fr)`, `align-items: stretch`), defensive `.is-broken` poster rules, `:focus-visible`, `tabular-nums`, and responsive breakpoints (`<= 1024px`, `<= 768px`, `<= 600px`).<br>- Bump `?v=11` on `external-anime.css` and `?v=1` on `external-anime.js`. | `static/css/external-anime.css`, `templates/external_anime.html` (cache-busters) | **No** | Low |
| **Batch E — Verification & Tests** | Add/update unit tests and run full verification:<br>- Add `templates/external_anime.html` to `test_key_pages_have_h1_headings` in `tests/test_seo_meta.py`.<br>- Add tests in `tests/test_external_anime.py` for: `return_to=/profile` → `Back to Profile`, `return_to=/schedule` → `Back to Schedule`, normalized format/status rendering (`TV Short`, `Finished`), and multi-season local match detection.<br>- Run `node --check static/js/external-anime.js`, CSS brace + illegal-token check, and `tests.test_external_anime`, `tests.test_seo_meta`, `tests.test_build`. | `tests/test_external_anime.py`, `tests/test_seo_meta.py` | **Tests only** | Low |

---

## 5. Tokens, 4-Theme Parity, Responsive & Test Checklist

### 5.1 Token & 4-Theme Rules (`static/css/core.css`)

- **Allowed tokens:** `--v2-canvas`, `--v2-surface`, `--v2-glass-bg`, `--v2-glass-bg-strong`, `--v2-glass-border`, `--v2-accent`, `--v2-accent-bright`, `--v2-accent-soft`, `--v2-accent-border`, `--v2-ink`, `--v2-ink-dark`, `--v2-muted`, `--v2-modal-*`, `--font-sans`, `--font-jp`.
- **Hairlines:** `--ext-hairline: color-mix(in srgb, var(--v2-glass-border) 60%, transparent)` (never invent `--v2-border-subtle`).
- **Banned tokens:** `--bg`, `--bg2`, `--card`, `--border`, `--text`, `--text-secondary`, `--primary`, `--primary-hover`, `--cyan`, `--surface-glass`.
- **4-Theme Parity:** Accent highlights (`★` score, `In Library`, live `•` airing dot, studio/seiyuu hover links, primary CTA hover) all derive from `var(--v2-accent)` / `var(--v2-accent-bright)`, working identically across Dark Blue, Dark Green, Dark Orange, and Crimson Rose. No per-anime `--accent-color: {{ anime.cover_color }}` injection that conflicts with the active user theme.
- **Glass discipline:** Zero nested `backdrop-filter`; hero controls use solid `var(--v2-ink)` (primary) and `var(--v2-surface)` / ghost (secondary).

### 5.2 Responsive Breakpoints

- **Desktop (`>= 1025px`):** Full-bleed hero with 2:3 right poster (`210px`); 6-column Facts Strip; 3-column Cast grid; `repeat(auto-fill, minmax(172px, 1fr))` Relations & More Like This grids.
- **Tablet (`769px – 1024px`):** Hero poster scales to `168px`; 3×2 Facts Strip; 2-column Cast grid; `minmax(160px, 1fr)` poster grids.
- **Mobile (`<= 768px` / `<= 600px`):** Hero poster hidden or compact above title (banner stays focal); 2-column Facts Strip; 1-column Cast rows; `repeat(auto-fill, minmax(136px, 1fr))` poster grids.

### 5.3 Verification Commands

- `node --check static/js/external-anime.js`
- CSS `{`/`}` balance + zero legacy/invented tokens check on `static/css/external-anime.css`
- Zero inline `<script>`, zero `style="..."`, zero `onerror=`/`onclick=` in `templates/external_anime.html`
- `.venv/bin/python -m unittest tests.test_external_anime tests.test_seo_meta tests.test_build -v`
- Visual confirmation by user across **Dark Blue**, **Dark Green**, **Dark Orange**, and **Crimson Rose** before moving External Anime to Locked in `AGENTS.md`.

---

## 6. Intentionally NOT Changed (and Why)

1. **`templates/external_anime_error.html` & `static/css/anime-not-found.css`** — already redesigned and listed under **Locked v2 Surfaces (`Error Pages`)** in `AGENTS.md`; passes `test_external_anime_detail_not_found_returns_404`.
2. **Download Hub modal (`samehadaku-downloader.js` / `.css`)** — Locked v2 surface; `external_anime.html` simply keeps the existing `[data-samehadaku-trigger]` hook intact.
3. **AniList / Tenrai fetcher & disk cache schema (`fetch_external_anime_metadata`, `get_cached_external_anime_info`)** — already caches characters, character images, relations, recommendations, and trailer URLs with stale-cache recovery (`test_cached_external_anime_refreshes_when_missing_character_images`).
4. **Local Anime Detail & Movie Detail (`templates/anime.html`, `anime-redesign.css`, `movie-detail.css`)** — Locked v2 surfaces; External Anime borrows their visual grammar without modifying them.
5. **Global Topbar structure (`templates/base.html` `#anibaseTopbar`)** — Locked v2 global shell; External Anime only overrides `{% block topbar_brand %}` cleanly as specified by `AGENTS.md` §3.

---

## 7. Post-Implementation Revisions (R1 – R4)

| Rev | Scope | Target Files | Status |
| --- | --- | --- | --- |
| **R1 — Topbar Back Pill, Hero Deduplication, Popularity & Backdrop Brightness** | 1. Ganti tombol `Back` menjadi `.home-micro-brand` (`< Back` pill sesuai `topbar.css` / `seiyuu.html` / `studio.html`) dengan `return_label` kontekstual.<br>2. Hilangkan info dobel: `.ext-hero-meta` hanya menampilkan skor, studio, dan genre (tanpa `Episodes · min`); `.ext-facts-strip` hanya berisi **Episodes** (`12 · 23m`), **Season**, **Dates**, dan **Popularity**.<br>3. Ubah format **Popularity** dari `#109,623` menjadi `109,623 users` (sesuai `Media.popularity` AniList yang merupakan jumlah pengguna).<br>4. Samakan kecerahan backdrop hero (khususnya fallback cover blur saat `banner` kosong) agar setara dengan `Anime Detail` (`brightness(0.88)` banner / `brightness(0.78)` cover blur). | `templates/external_anime.html`, `static/css/external-anime.css` | `completed` |
| **R2 — Editorial Split (Synopsis + Tags Left, Lazy-Load Trailer Right)** | 1. Gabungkan **Synopsis + Themes** di kiri (`max-width: 640px`) dan **Trailer** di kanan sejajar atas (~`55%` lebar, `16:9`) ketika trailer tersedia; saat trailer tidak ada, hapus ruang kosong kanan.<br>2. Trailer hanya memuat thumbnail + tombol play kustom; `<iframe>` (`youtube-nocookie.com/embed/...?autoplay=1&rel=0`) baru diinjeksi saat diklik. | `templates/external_anime.html`, `static/css/external-anime.css`, `static/js/external-anime.js` | `completed` |
| **R3 — Cast (12 + Show all) & More Like This (9 + Show more)** | 1. **Cast:** tampilkan 12 baris pertama dan tombol `Show all N` untuk membuka sisanya.<br>2. **More Like This:** tampilkan 1 baris penuh (9 poster pada desktop) dan tombol `Show more` untuk sisanya agar tidak ada baris menggantung 3 poster. | `templates/external_anime.html`, `static/css/external-anime.css`, `static/js/external-anime.js` | `completed` |
| **R4 — Cache-Buster, 4-Theme Check & Unit Tests** | 1. Naikkan cache-buster ke `external-anime.css?v=12` dan `external-anime.js?v=2`.<br>2. Cek paritas 4 tema (`--v2-*`) dan keseimbangan CSS.<br>3. Tambah unit test untuk label Popularity (`users`) dan lazy-load trailer (`data-embed-url` tanpa eager `<iframe>`). | `templates/external_anime.html`, `tests/test_external_anime.py`, `docs/m4-external-anime-plan.md` | `completed` |
| **R5 — Shared AniList Description Sanitizer (`<br>`, `<i>`/`<b>`, Entities, `~!spoiler!~`)** | 1. Buat helper bersama `sanitize_anilist_description_text()` dan `sanitize_anilist_description_paragraphs()` di `anibase/utils.py` + daftarkan Jinja filter `anilist_desc_text` & `anilist_desc_paragraphs` di `anibase/web/__init__.py`.<br>2. Konversi `<br>` menjadi pemisah paragraf, pertahankan hanya `<i>`/`<b>` seimbang (buang tag HTML lain secara aman), decode entitas (`&quot;`, `&amp;`, dll.), dan hapus penanda spoiler AniList (`~!teks!~`).<br>3. Hitung batas pemotongan "Read more" setelah teks dibersihkan agar tidak memotong di tengah tag/entitas.<br>4. Terapkan di seluruh pemakai deskripsi AniList: `templates/external_anime.html`, `templates/anime.html`, `anibase/web/routes_pages.py` (`_clean_studio_synopsis`), `anibase/web/helpers.py` (`get_movies`), dan `anibase/db.py` (`sync_anime_fts` / Spotlight).<br>5. Verifikasi warna `"In Local Library"` di halaman External memakai `var(--v2-accent-bright)`. | `anibase/utils.py`, `anibase/web/__init__.py`, `anibase/web/routes_pages.py`, `anibase/web/helpers.py`, `anibase/db.py`, `templates/external_anime.html`, `templates/anime.html` | `completed` |
| **R6 — External Cast Parity with Anime Detail (9 + Show all)** | 1. Samakan markup & class Cast di `templates/external_anime.html` dengan `templates/anime.html` (`.character-grid`, `.character-card`, `.character-image-wrap` 64×88 portrait 3:4, `object-fit: cover; object-position: top center`, `.cast-bridge`, `.va-name-link` + `.va-link-arrow` `↗`, kontras peran >= 4.5:1 via `--v2-muted` & `--v2-accent-bright`).<br>2. Ubah jumlah awal Cast dari `12` menjadi `9` dengan tombol `Show all N`.<br>3. Hapus seluruh CSS cast lama (`.ext-cast-*`, `.ext-char-avatar`, `.ext-va-avatar-wrap`, `.ext-va-link`) dari `static/css/external-anime.css` dan naikkan cache-buster (`css?v=13`, `js?v=3`). | `templates/external_anime.html`, `static/css/external-anime.css`, `static/js/external-anime.js` | `completed` |
| **R7 — Description & Cast Unit Tests** | Tambah unit test untuk deskripsi dengan `<br>`, `<i>`, entitas (`&quot;`, `&amp;`), `~!spoiler!~`, batas "Read more" setelah sanitasi, dan Cast 9 + `Show all N`. | `tests/test_external_anime.py`, `docs/m4-external-anime-plan.md` | `completed` |
