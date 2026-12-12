---
status: completed
---

# Setup & Setup Loading Surface Audit & Redesign Plan

Date: 12 December 2026
Status: `implemented` — verified & locked in `AGENTS.md` (Batch A → B → C → D → E)
Surface:
- **Setup (`/setup`):** `templates/setup.html`, `static/css/setup.css` (full rewrite from scratch), `static/js/setup.js` (new, extracted from 151 lines of inline `<script>`)
- **Setup Loading (rendered by `POST /setup`, synced via `POST/GET /setup/sync`):** `templates/setup_loading.html`, `static/css/setup-loading.css` (full rewrite from scratch), `static/js/setup-loading.js`
Backend: `anibase/web/routes_pages.py` (`setup_page()`), `anibase/web/api/settings_routes.py` (`setup_sync()`), `anibase/scanner.py` (`get_setup_sync_state()`, `run_setup_metadata_job()`), `anibase/web/helpers.py` (`redirect_to_setup_when_needed()`), `templates/base.html` (`support-pages.css` guard)
Tests & Build: `tests/test_setup.py` (new) or `tests/test_settings_paths.py`, `tests/test_seo_meta.py`, `tests/test_desktop.py`, `tests/test_watch_history.py`, `scripts/build_arch_linux.py` (`REQUIRED_ASSETS`)

## Scope and Design Decisions

- **Full CSS rewrite:** All **929 lines** of `static/css/setup.css` and **601 lines** of `static/css/setup-loading.css` (**1,530 lines total**, 0 `--v2-*` tokens, 58 hardcoded hex values, legacy `--primary`/`--cyan`) will be deleted and written cleanly from scratch using 100% `--v2-*` tokens (`static/css/core.css`).
- **Visual alignment (reusing Locked v2 surfaces):**
  - **Settings (`settings.html`, `settings.css`):** Borderless hairline-divided configuration rows, folder path input + `Browse` + ghost `×` remove buttons + `Add Folder` secondary button, compact 2×2 **Theme Preset** radio cards (`Dark Blue` / `Cobalt accent`, `Dark Orange` / `Amber accent`, `Dark Green` / `Emerald accent`, `Crimson Rose` / `Crimson accent`) with dual swatch dots and `Active` label, semantic alert banner (`#f97316` orange error + icon, distinguishable from Crimson Rose), and single solid `var(--v2-ink)` primary CTA.
  - **MAL Profile (`mal_profile.html`, `mal-profile.css`) & Movies (`movies.html`, `movies-redesign.css`):** Uppercase section eyebrows (`11px`, `letter-spacing: 0.1em`, `var(--v2-muted)`), full-width hairline stat/progress strip with `tabular-nums`, clean horizontal progress track, and quiet editorial footer colophon.
  - **Global Shell (`base.html`, `topbar.css`):** Standalone topbar-free full-bleed canvas (`{% block topbar %}{% endblock %}`) with flush outer padding `padding-inline: clamp(24px, 4.5vw, 64px)` and centered reading/form workspace (no floating navbar while onboarding is incomplete).
  - **Error Pages (`anime-not-found.css`):** Calm, minimal centered/split utility presentation without radial ambient blobs or decorative art cards.
- **Anti-slop filter (`design-taste-frontend` + `AGENTS.md` §3–4):**
  - Remove decorative fake UI mockups (`.setup-art` mini-browser cards `01 LIBRARY / 02 METADATA / 03 CINEMA` and `.prep-art` stacked play-disc cards).
  - Remove ambient radial blobs (`.setup-ambient`, `.prep-ambient`) and decorative top gradient bars (`.setup-card::before`, `.prep-panel::before`).
  - Remove static micro-dot (`.setup-status-dot` on `"First-time setup"` — micro-dots `•` are reserved strictly for live states like `Scanning` on `setup_loading.html`!).
  - Remove all marketing slogans (`"YOUR PRIVATE SCREENING ROOM"`, `"Your collection. Your own cinema."`, `"Your next escape. Almost ready."`, `"MAKE YOURSELF AT HOME"`, `"A moment of preparation for a lot of great stories."`, `"BLUE HOUR"`, `"GOLDEN HOUR"`, `"FOREST NIGHT"`).
  - Remove triple-repeated `"change later in Settings"` notes.
  - Extract 151 lines of inline `<script>` from `templates/setup.html` into `static/js/setup.js` (pass folder-picker URL via `data-pick-folder-url`).
  - Zero scatter reveal or parallax motion (utility/onboarding form pages per `AGENTS.md` §3).

---

## 1. Pre-Deletion Inventory (`setup.css`, `setup-loading.css`, `setup.html`, `setup_loading.html`)

### 1.1 Cross-File / Cross-Page Selector & Asset Audit

Verified via repo-wide grep across `templates/`, `static/`, `anibase/`, `scripts/`, and `tests/`:

- **Zero selectors from `static/css/setup.css` or `static/css/setup-loading.css` are referenced by any other page.**
- **One legacy link in `static/css/support-pages.css`:** Lines 4, 173, 216–217 match `:is(.support-page, .setup-body)`. However, `templates/base.html:82` only loads `support-pages.css` when `request.endpoint in ['studio_page', 'seiyuu_page', 'schedule', 'about', 'setup_loading']` — note that `'setup_page'` is NOT in that list and `'setup_loading'` is NOT a real Flask endpoint (`setup_loading.html` is rendered by `POST /setup` whose endpoint is `'setup_page'`). Removing `'setup_loading'` from `base.html:82` and dropping `setup-body` cleanly decouples Setup from legacy `support-pages.css`.
- **Missing build manifest entries (`scripts/build_arch_linux.py`):** `templates/setup.html` and `templates/setup_loading.html` are in `REQUIRED_ASSETS` (L38), but `static/css/setup.css`, `static/css/setup-loading.css`, `static/js/setup.js` (new), and `static/js/setup-loading.js` are **missing** from `REQUIRED_ASSETS`. Add all four in Batch B/D so release validation catches missing setup assets.

### 1.2 Current v1 Debt Summary

| File | Lines | `--v2-*` Tokens | Legacy Tokens | Hardcoded Hexes | Other Debt |
| --- | --- | --- | --- | --- | --- |
| `static/css/setup.css` | 929 | 0 | `--primary`, `--cyan` | 37 | Fake `.setup-art` CSS (~160 lines), `.setup-ambient` glow, boxed `.setup-card` + fake theme mini-cards (`BLUE HOUR`, etc.) |
| `static/css/setup-loading.css` | 601 | 0 | `--primary`, `--cyan` | 21 | Fake `.prep-art` stacked cards (~120 lines), `.prep-ambient` glow, boxed `.prep-panel` |
| `templates/setup.html` | 391 | — | — | — | 151 lines of inline `<script>` (L240–390); triple-repeated "change in Settings" copy; fake mockup HTML |
| `templates/setup_loading.html` | 104 | — | — | — | Missing `{% block meta_description %}`; AI-slop copy; fake stacked card art |
| `static/js/setup-loading.js` | 73 | — | — | — | Hardcoded AI-slop stage strings (`"Enjoy your next escape."`, `"Bringing the details together"`) |

### 1.3 IDs, Classes, Data Attributes, Form Names & Test Contracts

| Hook / Contract | Referenced By | Must Preserve? | Notes |
| --- | --- | --- | --- |
| Route `GET/POST /setup` (`setup_page`) | `routes_pages.py:128`, `helpers.py:274,289`, `test_desktop.py:374` | **Yes** | Redirects to `/` when `is_setup_complete(settings)` on GET; renders `setup_loading.html` on valid POST. |
| Route `GET/POST /setup/sync` (`setup_sync`) | `settings_routes.py:22`, `helpers.py:275`, `test_watch_history.py:330,3013,3509` | **Yes** | Host-only, requires `X-AniBase-Action-Token`, returns `{ok, running, done, error, stage, current, total, anime_count}`. |
| Route `POST /settings/pick-folder` (`pick_settings_folder`) | `setup.html:301`, `test_watch_history.py:3516` | **Yes** | Pass via `data-pick-folder-url="{{ url_for('pick_settings_folder') }}"` to `static/js/setup.js`. |
| Form field `name="action_token"` | `routes_pages.py:135` (`validate_action_token`) | **Yes** | Required hidden CSRF/action token input. |
| Form field `name="library_paths"` (multiple) | `routes_pages.py:142` (`request.form.getlist("library_paths")`) | **Yes** | All folder inputs keep `name="library_paths"`. |
| Form field `name="theme_preset"` (`dark-blue`, `dark-orange`, `dark-green`, `dark-rose`) | `routes_pages.py:146` (`THEME_PRESETS`) | **Yes** | Radio group with live `document.documentElement.dataset.theme` preview. |
| Setup DOM IDs: `#setupLibraryPathList`, `#setupAddLibraryPath`, `#setup_library_path_0`, `#setupFolderHelp`, `#settingsPickerMessage` | `setup.html` / new `static/js/setup.js` | **Yes** | Keep stable IDs; keep `.settings-path-row`, `.settings-browse-btn[data-picker][data-target]`, `.settings-remove-path-btn` or clean `setup-*` equivalents consistently inside `setup.js`. |
| Setup Loading DOM IDs & attributes: `#setupPreparation` (`data-sync-url`, `data-home-url`), `#setupState`, `#setupProgressLabel`, `#setupLoadingText`, `#setupProgressPercent`, `#setupProgressCount`, `#setupProgressBar`, `#setupProgressFill`, `#setupActions`, `#setupRetry` | `static/js/setup-loading.js:2-71` | **Yes** | Keep all IDs and `data-*` attributes intact so JS controller stays deterministic and testable. |
| `templates/setup.html` in `test_seo_meta.py:69` (`meta_description`) | `tests/test_seo_meta.py` | **Yes** | Preserve `{% block meta_description %}` and `<h1>`; also add `{% block meta_description %}` to `setup_loading.html` and add `setup.html` to `test_key_pages_have_h1_headings`. |

### 1.4 Reusable v2 Patterns vs New Setup-Specific Components

| Component | Reuse Pattern From | Implementation Approach |
| --- | --- | --- |
| Borderless hairline-divided form rows & path inputs | `settings.html`, `settings.css` (Library Folders section) | Single-column/split workspace on `--v2-canvas`, inputs on `--v2-surface` with `--v2-glass-border`, `Browse` secondary button, borderless ghost `×` remove button, `Add Folder` secondary button. |
| Compact 2×2 Theme Preset radio cards | `settings.html:374-396`, `settings.css` (Appearance section) | Identical 4 presets (`Dark Blue` / `Cobalt accent`, `Dark Orange` / `Amber accent`, `Dark Green` / `Emerald accent`, `Crimson Rose` / `Crimson accent`) with dual preview swatch dots and `Active` label — eliminates cheesy preview mockups. |
| Primary CTA + inline status/error notice | `settings.css`, `mal-profile.css`, `external-anime.css` | One solid `var(--v2-ink)` button with `var(--v2-ink-dark)` text (`Save & Scan Library`); semantic orange error banner (`#f97316` + SVG icon, distinct from Crimson Rose). |
| Editorial header + hairline progress/stage list | `mal-profile.css` (stat strip), `movies-redesign.css` (colophon) | Clean `AniBase` wordmark header (matching `#anibaseTopbar` mark), `tabular-nums` percentage + folder counter strip, 3px–4px accent progress bar (`var(--v2-accent)`), borderless numbered 3-stage list (`01`, `02`, `03`). |
| **New (Setup-specific)** | — | **1) Standalone Onboarding Shell:** topbar-free full-height layout (`min-height: 100dvh`) with centered reading/form rail (`max-width: 760px` on Setup, `max-width: 680px` on Setup Loading) and equal `clamp(24px, 4.5vw, 64px)` outer padding — focused utility flow without decorative left-column art.<br>**2) Live Stage Indicator (Setup Loading):** genuine live `•` micro-dot on `Scanning` / `Fetching metadata` status pill that turns solid check/accent on `Complete` and semantic orange on `Error`. |

---

## 2. Complete UI States Matrix

### 2.1 Setup Page (`/setup` — `templates/setup.html`)

| State | Current Behavior | Gaps / Issues | Target v2 Behavior |
| --- | --- | --- | --- |
| **1. Initial / Empty (first run)** | Shows 1 empty path input, remove button disabled, `dark-blue` selected, decorative left mockup column. | Left column wastes ~45% viewport on fake mockup & filler copy; inline `<script>` handles DOM. | Clean focused layout: header (`AniBase` + `Initial Setup`), Step 1 (Library Folders with 1 input + `Browse` + `Add Folder`), Step 2 (Theme Preset 2×2 grid), single primary CTA `Save & Scan Library`. |
| **2. Multiple Folders Added** | Clicking `Add another folder` focuses an existing empty input or clones row; remove button enabled when `rows.length > 1`. | Cloned row relies on DOM cloning of first row; no path existence hint before submit. | Clean row template helper in `static/js/setup.js`; keeps focus management & accessible `aria-label` per row; optional `Remove` clears input when only 1 row remains. |
| **3. Folder Picker Loading (`Browse`)** | Button disables and changes label to `Opening...`; POSTs to `/settings/pick-folder`. | Good behavior; keep non-blocking. | Preserve disabled state + `Opening...` label; restore cleanly in `finally`. |
| **4. Folder Picker Error / Headless OS** | Shows text in `#settingsPickerMessage` with `.error` class. | Plain text without icon; error color not explicitly separated from Crimson Rose. | Semantic orange (`#f97316`) inline alert with warning icon; clear message: `"Folder picker unavailable. Enter the folder path manually."` |
| **5. Validation Error (empty path / POST error)** | Client-side blocks empty submit into `#settingsPickerMessage`; server-side renders `.setup-alert` banner. | Two separate visual styles for client vs server errors. | Unified semantic orange error banner (`role="alert"`, icon + message) for both server-rendered `{{ error }}` and client validation (`"Add at least one anime library folder to continue."`). |
| **6. Live 4-Theme Preview** | Radio change updates `document.documentElement.dataset.theme` immediately. | Works well, but theme cards had fake mini-UIs & hardcoded hex backgrounds. | Preserve instant `dataset.theme` preview; active border, swatch, focus ring, and accents shift live across all 4 themes via `--v2-*`. |
| **7. Submitting** | Disables submit button and changes text to `"Preparing your library..."`; restores on `pageshow` (bfcache). | Good; keep. | Disable button, set `aria-busy="true"`, label `"Saving settings..."`; reset on `pageshow`. |
| **8. Already Completed (`GET /setup`)** | Backend redirects `302` to `/` (`index`). | Works properly. | Keep unchanged. |

### 2.2 Setup Loading Page (`templates/setup_loading.html` & `static/js/setup-loading.js`)

| State | Current Behavior | Gaps / Issues | Target v2 Behavior |
| --- | --- | --- | --- |
| **1. Stage 1 — Scanning (`stage: "scan"`)** | Indeterminate shimmer bar when `total == 0`, percentage `0–45%` when `total > 0`, text `"Finding your collection"`. | Shimmer animation & marketing copy (`"Your next escape. Almost ready."`). | Live `•` micro-dot pill `Scanning`; heading `"Scanning library folders"`; clean `tabular-nums` percentage (`—` or `XX%`) + `X / Y folders`; subtle accent indeterminate/determinate bar (honoring `prefers-reduced-motion`). |
| **2. Stage 2 — Metadata (`stage: "metadata"`)** | Progress `45–95%`, text `"Bringing the details together"`, step `01` marked `.is-done`. | Vague copy. | Live `•` micro-dot pill `Indexing`; heading `"Matching anime metadata"`; counter `X / Y anime` (or `X / Y titles`); step `01` shows crisp checkmark SVG, step `02` active. |
| **3. Stage 3 — Complete with Titles (`stage: "complete"`, `anime_count > 0`)** | `100%`, `Ready`, `"Opening your library. Enjoy your next escape."`, redirects to `/` after `1200ms`. | Cheesy slogan `"Enjoy your next escape."`. | Pill `Complete` (no pulsing dot); heading `"Library ready"`; copy `"N anime indexed. Opening library..."`; redirects cleanly to `/`. |
| **4. Stage 3 — Complete Empty (`anime_count == 0`)** | Copy changes to `"No anime folders found yet. You can adjust your paths in Settings."`, still redirects after `1200ms` (too fast to read!). | 1.2s auto-redirect gives user no time to read the empty-folder notice! | Keep notice `"No anime folders were found in the selected paths. You can update folders in Settings."` and show `Open Library` + `Back to Settings` (or longer 2.5s pause) — better: let `Open Library` / `Edit Folders` stay clickable OR pause `2200ms` before redirecting so existing flow still auto-enters cleanly while readable. |
| **5. Error / Timeout / 409 Sync Conflict** | Sets `data-error="true"`, pill `"Needs attention"`, heading `"We couldn't finish the scan"`, shows `Try again` + `Open library`. | Hides actual error detail (e.g. `409 sync_in_progress` vs network timeout); uses red/error styling that may blend with Crimson Rose. | Semantic orange (`#f97316`) error pill `Scan failed` + icon; heading `"Library scan interrupted"`; specific fallback message (shows server message on 409 conflict or safe default `"Your settings are saved. Check the folder path and try again, or open the library now."`); keeps `Try again` (primary) + `Open Library` (secondary). |
| **6. No JavaScript (`<noscript>`)** | Shows link to `index`. | Works, needs clean v2 styling. | Clean hairline notice with link to `/`. |

---

## 3. Copy & Microcopy Audit (`setup.html`, `setup_loading.html`, `setup-loading.js`)

### 3.1 `templates/setup.html`

| Location | Current Copy | Issue | Proposed Replacement |
| --- | --- | --- | --- |
| L18–21 (Header badge) | `• First-time setup` | Static micro-dot on non-live label (`AGENTS.md` §3). | `Initial Setup` (plain uppercase muted text, no dot). |
| L26 (Kicker) | `YOUR PRIVATE SCREENING ROOM` | Decorative marketing slogan (banned by `AGENTS.md` §4). | **Delete** (replace left art column with concise header). |
| L27 (`<h1>`) | `Your collection. Your own cinema.` | Marketing tagline with italic flourish. | `Set up AniBase` (promote directly to the page's single `<h1>`). |
| L28 (Intro copy) | `Connect your local anime folders, choose your atmosphere, and AniBase will index artwork, metadata, and episodes automatically.` | Marketing word `"atmosphere"`, wordy. | `Choose the local folders AniBase scans and select an accent theme. Your video files stay untouched on disk.` |
| L30–50 (Fake art) | `01 LIBRARY`, `02 METADATA`, `03 CINEMA` | Fake decorative UI mockup (`AGENTS.md` §4). | **Delete entire `.setup-art` block.** |
| L52–80 (Benefits list) | `Local-first by design`, `Smart metadata matching`, `Flexible anytime` | AI buzzword (`Smart`), marketing filler, repeats Settings note. | **Delete redundant marketing list** (core fact already stated in one plain line above). |
| L86–89 (Form heading) | `GETTING STARTED` / `Set up AniBase` / `2 quick steps` | Redundant second heading + filler pill `"2 quick steps"`. | **Delete** (page already has `<h1>Set up AniBase</h1>`). |
| L106–107 (Step 01) | `Connect your library` / `Point AniBase to one or more folders containing your anime collection.` | Slightly fluffy (`Connect`). | `Library Folders` / `Choose the local folders AniBase scans and indexes.` *(matches Settings v2 verbatim!)* |
| L113 (Helper) | `Choose a root folder containing your anime folders, for example D:/Anime or /media/anime.` | Good, keep concise. | `Add each root folder that contains anime series folders, e.g. D:/Anime or /media/anime.` |
| L139 (Add button) | `Add another folder` | Slightly wordy vs Settings v2 (`Add Path`). | `Add Folder` |
| L143 & L232 (Duplicate notes) | `You can add or edit folders later in Settings.` + `You can change your library folders and theme anytime in Settings.` | Repeated 3 times across the page! | Keep **one** single quiet footer line: `You can change folders, themes, and integrations later in Settings.` |
| L153–154 (Step 02) | `Choose your atmosphere` / `Select an obsidian accent palette to preview live across the interface.` | Marketing buzzwords (`atmosphere`, `obsidian`). | `Appearance` / `Select the accent palette used across AniBase. Applies live as a preview.` *(matches Settings v2!)* |
| L164, 179, 194, 209 (Theme labels) | `BLUE HOUR`, `GOLDEN HOUR`, `FOREST NIGHT`, `Cool, calm, and cinematic.`, `Warm, vivid, and inviting.`, `Fresh and understated.`, `Deep crimson and rose.` | Cheesy marketing taglines. | Match Settings v2 exactly: **Dark Blue** (`Cobalt accent`), **Dark Orange** (`Amber accent`), **Dark Green** (`Emerald accent`), **Crimson Rose** (`Crimson accent`). |
| L226 (Submit CTA) | `Enter AniBase` | Theatrical; unclear what happens next (it saves & starts scanning). | `Save & Scan Library` |
| L312, 318 (Picker errors) | `Unable to open picker. You can still type the path manually.` | Fine, tighten slightly. | `Folder picker unavailable. Enter the folder path manually.` |
| L380 (Submitting) | `Preparing your library...` | Fine. | `Saving settings...` |

### 3.2 `templates/setup_loading.html` & `static/js/setup-loading.js`

| Location | Current Copy | Issue | Proposed Replacement |
| --- | --- | --- | --- |
| `setup_loading.html:13` | `YOUR PRIVATE SCREENING ROOM` | Banned marketing slogan. | `Library Scan` (plain muted label). |
| `setup_loading.html:18` | `MAKE YOURSELF AT HOME` | Filler slogan. | `INITIAL INDEXING` (uppercase eyebrow). |
| `setup_loading.html:19` (`<h1>`) | `Your next escape. Almost ready.` | Cheesy marketing slogan. | `Indexing your library` |
| `setup_loading.html:20` | `A moment of preparation for a lot of great stories. We're indexing your local anime folders and matching artwork.` | Pure AI slop (`a lot of great stories`). | `AniBase is scanning your folders and fetching local metadata. Your video files are never modified.` |
| `setup_loading.html:22-34` | `.prep-art` stacked play-disc mockup | Fake decorative UI mockup. | **Delete entire `.prep-art` block.** |
| `setup_loading.html:38` | `Your files stay right where they are.` | Redundant once stated cleanly in subtitle. | Fold into subtitle above (no duplicate callout). |
| `setup_loading.html:48-49` | `Getting things ready` / `Connecting to your library scanner.` | Generic. | `Starting library scan` / `Reading configured library folders.` |
| `setup_loading.html:64-80` | `Find your collection`, `Bring the details together`, `Welcome to your library` / `Everything organized in one place, ready to watch.` | Marketing fluff. | `01` **Scan folders** (`Discover local anime series and episode files.`) · `02` **Match metadata** (`Fetch titles, posters, and series details.`) · `03` **Open library** (`Finish indexing and open AniBase.`) |
| `setup_loading.html:100` | `LOCAL FILES · YOUR COLLECTION · YOUR SPACE` | Marketing tagline footer. | `AniBase · Setup` (matching v2 editorial colophons). |
| `setup-loading.js:24-25` | `['Finding your collection', 'Bringing the details together', 'Your library is ready']` / `'Opening your library. Enjoy your next escape.'` | AI slop (`Enjoy your next escape.`). | Labels: `['Scanning library folders', 'Matching anime metadata', 'Library ready']`<br>Descriptions: `['Reading configured folders and indexing video files.', 'Matching titles and caching posters and series info.', 'Indexing complete. Opening your library.']` |
| `setup-loading.js:31` | `'Discovering folders'` | Slightly fluffy (`Discovering`). | `'Checking folders'` (and `${current} / ${total} folders` on scan, `${current} / ${total} titles` on metadata, `${count} anime indexed` on complete). |
| `setup-loading.js:64-66` | `Needs attention` / `We couldn't finish the scan` | Vague. | State: `Scan failed` · Label: `Library scan interrupted` · Copy: `Your settings are saved. Check your folder paths and try again, or open the library now.` |

---

## 4. Proposed v2 Page Structure & Execution Batches

### 4.1 New Page Layouts

#### A. Setup (`/setup` — `templates/setup.html`)
Focused single-column utility shell (flush `clamp(24px, 4.5vw, 64px)` outer padding, centered `max-width: 720px` rail — clean, immediate, zero fake mockups, aligned with `Settings` v2):

```text
┌──────────────────────────────────────────────────────────────────────┐
│ [▶] AniBase                                            INITIAL SETUP │
├──────────────────────────────────────────────────────────────────────┤
│ <h1>Set up AniBase</h1>                                              │
│ Choose the local folders AniBase scans and select an accent theme.   │
│ Your video files stay untouched on disk.                             │
│                                                                      │
│ [⚠ Error banner — shown only on validation or server error]          │
│                                                                      │
│ 01 · LIBRARY FOLDERS                                                 │
│ Choose the local folders AniBase scans and indexes.                  │
│ ┌───────────────────────────────────────┐ ┌──────────┐ ┌───┐         │
│ │ /media/anime                          │ │ Browse   │ │ × │         │
│ └───────────────────────────────────────┘ └──────────┘ └───┘         │
│ [ + Add Folder ]                                                     │
│ ──────────────────────────────────────────────────────────────────── │
│ 02 · APPEARANCE                                                      │
│ Select the accent palette used across AniBase. Applies live.         │
│ ┌──────────────────────────┐  ┌──────────────────────────┐           │
│ │ Dark Blue         ● ● Act│  │ Dark Orange         ● ●  │           │
│ │ Cobalt accent            │  │ Amber accent             │           │
│ └──────────────────────────┘  └──────────────────────────┘           │
│ ┌──────────────────────────┐  ┌──────────────────────────┐           │
│ │ Dark Green        ● ●    │  │ Crimson Rose        ● ●  │           │
│ │ Emerald accent           │  │ Crimson accent           │           │
│ └──────────────────────────┘  └──────────────────────────┘           │
│ ──────────────────────────────────────────────────────────────────── │
│ You can change folders and theme later in Settings. [ Save & Scan → ]│
└──────────────────────────────────────────────────────────────────────┘
```

#### B. Setup Loading (`templates/setup_loading.html`)
Clean centered indexing monitor (`max-width: 660px` rail, matching the exact shell and typography of Setup):

```text
┌──────────────────────────────────────────────────────────────────────┐
│ [▶] AniBase                                             LIBRARY SCAN │
├──────────────────────────────────────────────────────────────────────┤
│ INITIAL INDEXING                                        [• Scanning] │
│ <h1>Indexing your library</h1>                                       │
│ AniBase is scanning your folders and fetching local metadata.        │
│                                                                      │
│ 45%                                                    12 / 26 titles│
│ ████████████████░░░░░░░░░░░░░░░░░░░░░                                │
│ ──────────────────────────────────────────────────────────────────── │
│ [✓] 01  Scan folders     Discover local anime series & episode files │
│ [•] 02  Match metadata   Fetch titles, posters, and series details   │
│ [ ] 03  Open library     Finish indexing and open AniBase            │
│ ──────────────────────────────────────────────────────────────────── │
│ [ Try again ]  [ Open Library → ]   (shown only on error state)      │
│ Artwork continues caching in the background after the library opens. │
│                                                                      │
│ AniBase · Setup                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

### 4.2 Execution Batches (Ordered by Impact; Backend Isolated)

| Batch | Goal & Scope | Files Touched | Touches Backend / Contracts? | Risk |
| --- | --- | --- | --- | --- |
| **Batch A — Backend & Base Cleanup** *(isolated backend/shell batch)* | 1. Remove unused `'setup_loading'` entry from `support-pages.css` guard in `templates/base.html:82`.<br>2. Register `'static/css/setup.css'`, `'static/css/setup-loading.css'`, `'static/js/setup.js'`, and `'static/js/setup-loading.js'` in `scripts/build_arch_linux.py` `REQUIRED_ASSETS`.<br>3. Verify `setup_page()` (`anibase/web/routes_pages.py`) preserves `POST /setup` validation, `THEME_PRESETS` fallback, and `action_token` enforcement with zero contract regression. | `templates/base.html`, `scripts/build_arch_linux.py` | **Minimal (Base shell & build manifest only; no API/route contract change)** | Very Low |
| **Batch B — Extract `static/js/setup.js` & Clean `static/js/setup-loading.js`** | 1. Extract all 151 lines of inline `<script>` from `templates/setup.html` into `static/js/setup.js` (reading `data-pick-folder-url` from the form/root, unified error display, live theme preview, bfcache `pageshow` reset).<br>2. Replace AI-slop stage strings in `static/js/setup-loading.js` with plain functional copy, expose distinct `titles` vs `folders` counter labels, surface safe conflict/error status cleanly, and pause `2200ms` when `anime_count == 0` so the empty-library notice is readable. | `static/js/setup.js` (new), `static/js/setup-loading.js` | **No** | Low |
| **Batch C — Rebuild `templates/setup.html` & `templates/setup_loading.html` (v2 Markup & Copy)** | 1. Rewrite `templates/setup.html`: remove `.setup-ambient`, `.setup-art`, `.setup-benefits`, inline `<script>`, and marketing copy; align folder rows and 2×2 Theme Preset radio cards with Settings v2; preserve `action_token`, `library_paths`, `theme_preset`, and all DOM IDs.<br>2. Rewrite `templates/setup_loading.html`: add `{% block meta_description %}`, remove `.prep-ambient` and `.prep-art`, apply clean progress strip + 3-stage list + error action bar; preserve every ID and `data-*` attribute used by `setup-loading.js`. | `templates/setup.html`, `templates/setup_loading.html` | **No** | Medium |
| **Batch D — Rewrite `static/css/setup.css` & `static/css/setup-loading.css` from Scratch (v2)** | Delete all 929 lines of `setup.css` and 601 lines of `setup-loading.css` and write compact v2 stylesheets:<br>- 100% `--v2-*` tokens (0 legacy tokens, 0 `backdrop-filter`, 0 hardcoded surface/accent hex except the 4 theme preview swatches & semantic orange `#f97316` error).<br>- Flush `padding-inline: clamp(24px, 4.5vw, 64px)` shell, `tabular-nums` counters/step numbers, `:focus-visible` rings, responsive breakpoints (`<= 768px`, `<= 520px`), `prefers-reduced-motion: reduce`.<br>- Bump cache-busters (`setup.css?v=7`, `setup.js?v=1`, `setup-loading.css?v=4`, `setup-loading.js?v=2`). | `static/css/setup.css`, `static/css/setup-loading.css`, `templates/setup.html`, `templates/setup_loading.html` | **No** | Low |
| **Batch E — Verification & Tests** | 1. Add `'templates/setup.html'` and `'templates/setup_loading.html'` to `test_key_pages_have_h1_headings` and `'templates/setup_loading.html'` to `test_child_templates_define_meta_descriptions` in `tests/test_seo_meta.py`.<br>2. Add targeted Setup page tests (GET `/setup` when incomplete renders form & 4 themes, GET `/setup` redirects to `/` when complete, POST `/setup` with empty paths returns error, POST `/setup` with valid path renders `setup_loading.html` with `data-sync-url` and saves `theme_preset`).<br>3. Run `node --check` on `setup.js` & `setup-loading.js`, CSS brace + token audit, and `tests.test_seo_meta`, `tests.test_desktop`, `tests.test_build`, `tests.test_watch_history` (setup sync cases). | `tests/test_seo_meta.py`, `tests/test_settings_paths.py` (or `tests/test_setup.py`), `docs/m5-setup-plan.md` | **Tests only** | Low |

---

## 5. Tokens, 4-Theme Parity, Responsive & Test Checklist

### 5.1 Token & 4-Theme Rules (`static/css/core.css`)

- **Allowed tokens:** `--v2-canvas`, `--v2-surface`, `--v2-glass-bg`, `--v2-glass-bg-strong`, `--v2-glass-border`, `--v2-accent`, `--v2-accent-bright`, `--v2-accent-soft`, `--v2-accent-border`, `--v2-ink`, `--v2-ink-dark`, `--v2-muted`, `--font-sans`.
- **Hairlines:** `color-mix(in srgb, var(--v2-glass-border) 60%, transparent)` (never invent `--v2-border-subtle`).
- **Banned tokens:** `--bg`, `--bg2`, `--card`, `--border`, `--text`, `--text-secondary`, `--primary`, `--primary-hover`, `--cyan`, `--surface-glass`.
- **Allowed hex exceptions (per `AGENTS.md` §2):**
  1. Theme preview swatches on the 4 Theme Preset cards (`#3b82f6`/`#60a5fa`, `#f59e0b`/`#fbbf24`, `#10b981`/`#34d399`, `#e11d48`/`#fb7185`).
  2. Semantic error color (`#f97316` orange) paired with an SVG alert icon so errors stay clearly distinguishable on **Crimson Rose**.
- **4-Theme Parity:** Selecting any of the 4 theme radio cards immediately flips `data-theme` on `<html>`, updating active card border, focus rings, step accents, live `•` dot, and progress bar fill identically across Dark Blue, Dark Green, Dark Orange, and Crimson Rose.

### 5.2 Responsive Breakpoints

- **Desktop (`>= 769px`):** Centered `720px` (Setup) / `660px` (Setup Loading) rail inside full-width outer padding `clamp(24px, 4.5vw, 64px)`; 2×2 Theme Preset grid; inline path input + `Browse` + `×` row; footer note left + primary CTA right.
- **Mobile (`<= 768px` / `<= 520px`):** Path row wraps `Browse` + `×` cleanly below input when cramped (or compact row); Theme Preset grid collapses to 1 column (`<= 520px`); footer note stacks above full-width primary CTA; progress header stacks cleanly.

### 5.3 Verification Commands

- `node --check static/js/setup.js && node --check static/js/setup-loading.js`
- CSS `{`/`}` balance + zero legacy/invented tokens + zero `backdrop-filter` check on `static/css/setup.css` and `static/css/setup-loading.css`
- Zero inline `<script>`, zero `style="..."`, zero `onclick=`/`onerror=` in `templates/setup.html` and `templates/setup_loading.html`
- `.venv/bin/python -m unittest tests.test_seo_meta tests.test_desktop tests.test_build -v` (+ new setup tests)
- Visual confirmation by user across **Dark Blue**, **Dark Green**, **Dark Orange**, and **Crimson Rose** before moving Setup to Locked in `AGENTS.md`.

---

## 6. Intentionally NOT Changed (and Why)

1. **`POST /setup/sync` & `run_setup_metadata_job()` (`anibase/web/api/settings_routes.py`, `anibase/scanner.py`)** — Already covered by security & conflict tests (`test_sync_conflict_returns_409`, `test_setup_sync_from_lan_is_rejected`, and error-leakage guard in `tests/test_watch_history.py`). Keeping the polling API contract untouched prevents breaking host-only/LAN security guarantees.
2. **`redirect_to_setup_when_needed()` (`anibase/web/helpers.py`)** — Already verified by `tests/test_desktop.py` (redirects web views to `/setup` while keeping desktop API endpoints accessible).
3. **`POST /settings/pick-folder` (`anibase/web/api/path_routes.py`)** — Shared native OS folder picker endpoint used by both Setup and Locked v2 Settings; keep contract unchanged.
4. **Topbar omission (`{% block topbar %}{% endblock %}`)** — Setup is an incomplete-onboarding gate; hiding `#anibaseTopbar` prevents users from navigating to broken routes before a library path is configured.
5. **No parallax or scatter reveal animations** — Per `AGENTS.md` §3, utility/form pages (Settings, About, MAL Profile, Setup) stay crisp and calm without scroll parallax or scatter entrances.
