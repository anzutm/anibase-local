# AGENTS.md — AniBase Local

Single source of truth for engineering, design, and workflow rules in this repository. Verified directly against the codebase; no other agent rule files (`CLAUDE.md`, `.cursorrules`, `.github/copilot-instructions.md`) exist.

## 1. Tech Stack, Structure & Commands

- **Stack:** Python 3, Flask (`create_app()` in `anibase/__init__.py`), Jinja2 (`templates/`), SQLite + FTS5 (`anibase/db.py`), Vanilla ES6+ JS & CSS (`static/`), Plyr (`static/plyr.js`), FFmpeg media/thumbnail/subtitle pipeline (`anibase/ffmpeg.py`, `anibase/thumbnails.py`, `anibase/subtitles.py`).
- **Core Layout:**
  - `main.py` — web server entry point | `tray_ui.py` — desktop tray app | `anibase/desktop/` — desktop helpers.
  - `anibase/` — core services (`constants.py`, `db.py`, `scanner.py`, `metadata.py`, `watch.py`, `watcher.py`, `watchlist_tracker.py`, `download_manager.py`, `settings.py`, `utils.py`, `crypto.py`).
  - `anibase/integrations/` — AniList, MyAnimeList, Samehadaku, Lendrive, AniSkip, Discord RPC.
  - `anibase/web/` — `routes_pages.py` (HTML routes), `routes_api.py` (API registry), `helpers.py` (view/context helpers), and `api/` (`library_routes.py`, `media_routes.py`, `downloads_routes.py`, `settings_routes.py`, `tracking_routes.py`, `backup_routes.py`, `path_routes.py`, `desktop_tracker_routes.py`).
  - `templates/` (Jinja2 views & `_*.html` partials), `static/` (CSS, ES6+ JS, offline `fonts/neue-montreal/` & `fonts/Noto_Serif_JP/`), `tests/` (unittest suite).
- **Commands:**
  - **Dev server:** `./run_server.sh` (or `.venv/bin/python main.py`) | **Tray:** `./run_tray.sh`
  - **Targeted tests (prefer over full suite):** `.venv/bin/python -m unittest tests.<module> -v`
    Common modules: `tests.test_movie_player`, `tests.test_seo_meta`, `tests.test_shortcuts`, `tests.test_spotlight`, `tests.test_samehadaku`, `tests.test_lendrive`, `tests.test_settings_paths`, `tests.test_external_anime`, `tests.test_mal_profile`.
  - **Static sanity:** `node --check static/<file>.js`; check CSS `{`/`}` balance; bump `?v=N` cache-busters in templates whenever editing static CSS/JS.

## 2. Actual Theme Tokens (`static/core.css`)

Themes switch via `:root` (**Dark Blue**, default), `:root[data-theme="dark-green"]`, `:root[data-theme="dark-orange"]`, and `:root[data-theme="dark-rose"]` (**Crimson Rose**).

| Category                    | Actual CSS Variables                                                                                                             | Theme Values                                                                                     |
| --------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| **Canvas & Surface**        | `--v2-canvas`, `--v2-surface`, `--v2-glass-bg`, `--v2-glass-bg-strong`, `--v2-container-max`                                     | `#040607`, `#0b0e11`, `rgba(15,18,20,0.58)`, `rgba(12,15,17,0.88)`, `1440px`                     |
| **Borders**                 | `--v2-glass-border`, `--v2-accent-border`, `--v2-modal-border`                                                                   | `rgba(255,255,255,0.10)`, theme accent `@ 0.42`, `color-mix(--v2-accent-border 34%, white 11%)`  |
| **Unified Modal Glass**     | `--v2-modal-backdrop`, `--v2-modal-backdrop-blur`, `--v2-modal-bg`, `--v2-modal-blur`, `--v2-modal-shadow`                       | `rgba(4,6,7,0.56)`, `blur(6px)`, `rgba(10,13,17,0.76)`, `blur(28px) saturate(150%)`              |
| **Text & Ink**              | `--v2-ink`, `--v2-ink-dark`, `--v2-muted`                                                                                        | `#f4f4f5`, `#09090b`, `#98a2b3`                                                                  |
| **Active Accent**           | `--v2-accent`, `--v2-accent-bright`, `--v2-accent-soft`, `--v2-accent-border`                                                    | **Blue:** `#3b82f6`/`#60a5fa` · **Green:** `#10b981`/`#34d399` · **Orange:** `#f59e0b`/`#fbbf24` · **Rose:** `#e11d48`/`#fb7185` |
| **Legacy Compat (v1 only)** | `--bg`, `--bg2`, `--card`, `--border`, `--text`, `--text-secondary`, `--primary`, `--primary-hover`, `--cyan`, `--surface-glass` | Do not introduce in new v2 work; migrate v1 pages to `--v2-*` during redesign.                   |

**Strict Token Rule:** NEVER hardcode accent or surface hex/rgba values in CSS, inline HTML, or JS string templates. Always reference the `--v2-*` variables above so all three themes stay 100% synchronized.

## 3. AniBase v2 Design System & Anti-AI-Slop Baseline

- **Typography, Canvas & Layout Scale:** Offline `Neue Montreal` (`--font-sans`) with offline `Noto Serif JP` (`--font-jp` + automatic CJK fallback inside `--font-sans`). Always apply `font-variant-numeric: tabular-nums` to clocks, scores, counters, durations, episode numbers, and countdowns. Obsidian canvas `#040607` (`--v2-canvas`) with subtle SVG film grain. Full-page v2 layouts MUST span `width: 100%` with horizontal gutter `padding-inline: clamp(24px, 4.5vw, 64px)` (NO `max-width: var(--v2-container-max)` cap on outer page shells) so outer edges stay laser-flush with `#anibaseTopbar` (`left/right: clamp(24px, 4.5vw, 64px)`) across all viewport widths. Reserve `--v2-container-max` (`1440px`) only for intentionally centered inner reading blocks if needed.
- **Dark Glass & Backdrop Root Discipline:**
  - All modals and popovers MUST use `--v2-modal-*` tokens (`rgba(10,13,17,0.76)` + `blur(28px) saturate(150%)`) so busy hero/video backgrounds never bleed through and compromise legibility.
  - NEVER nest `backdrop-filter` or leave `opacity`/animation `fill-mode: both|forwards` on an ancestor wrapping a glass card—place backdrop dim/blur on a sibling element or `::before` pseudo-element (`z-index: 0`) to prevent CSS Backdrop Root failures in Zen Browser (Gecko) and Chromium.
- **Borderless Editorial Hygiene:**
  - Zero box-in-box nesting, zero capsule/pill spam, and zero stacked horizontal dividers—separate groups with whitespace, typography contrast, and subtle dark-glass row hover.
  - Use accent micro-dots (`•`) **only** on genuine active/live status indicators (`Releasing`, `External Player`, `LIVE NOW`, active watching states)—never on static section headings or static eyebrows. Do not replace removed dots with decorative lines or icons; keep heading text flush-left with content below.
  - Never use OS emojis as UI icons; always use crisp inline SVGs (`stroke="currentColor"`, `aria-hidden="true"`).
- **Uniform Control Hierarchy:**
  - **Primary CTA:** solid off-white (`var(--v2-ink)` / `#f4f4f5`) with dark ink (`var(--v2-ink-dark)`).
  - **Secondary CTA:** subtle dark glass or borderless ghost.
  - **Close (`×`):** borderless ghost icon button (no thick circular border).
  - **Back button:** unified `14×14` left chevron SVG (`<polyline points="15 18 9 12 15 6"></polyline>`, `stroke-width="2.2"`) across Detail, Player, Seiyuu, Download Hub, and error pages. On detail/sub-view pages (Detail, Seiyuu, Studio, External Anime), the `< Back` pill replaces the top-left `AniBase` logo pill in `#anibaseTopbar` (via `{% block topbar_brand %}`)—never stack two pills in the top-left corner.
- **Defensive CSS (Mandatory):**
  - **Posters/Thumbnails:** `overflow: hidden; contain: layout paint;` on frame, `font-size: 0; color: transparent;` on `<img>`, plus `onerror` fallback / `.is-broken` obsidian placeholder so raw `alt` text never overflows into adjacent columns.
  - **Long text:** `min-width: 0` on flex/grid children + `text-overflow: ellipsis` or `-webkit-line-clamp`.
  - **Sticky toolbars:** solid opaque `var(--v2-canvas)` top mask closing the gap beneath the floating topbar so scrolled rows never peek above the toolbar.
  - **Right-aligned numbers/countdowns:** fixed grid track width + `white-space: nowrap` + `text-align: right` + `tabular-nums`.
- **Motion, Scatter Reveal & Parallax Discipline (Default Checklist for New v2 Pages):**
  - **Scope:** Whenever redesigning or building a new v2 page, explicitly evaluate and include **Parallax** (`translate3d` in `rAF`) on cinematic hero banners (Home, Detail, Movies, External Anime) and **Scatter Scroll-Reveal** (`IntersectionObserver` + GPU WAAPI `element.animate()`) on browsable collections/timelines/rosters (Home, Movies, Detail episodes, Schedule, Seiyuu, Studio). Do not force parallax/scatter onto utility or form pages (Settings, About, MAL Profile).
  - **One-Shot & Anti-Flicker:** Guard scatter reveals with a one-shot flag (`dataset.scatterDone = '1'`) so cards never double-trigger; never leave WAAPI/CSS `fill: 'both'|'forwards'` pinned after completion (prevents `backdrop-filter` breaks and page-transition flicker in Zen Browser/Gecko).
  - **Lightweight List Mode & Accessibility:** In dense list views, cap stagger batches and use subtle vertical `translateY` only (no heavy dispersion). Always honor `prefers-reduced-motion: reduce`, and keep Hero slideshows advancing even while the cursor hovers over the Hero.

## 4. Data, Language & Interaction Conventions

- **100% English UI:** All static/dynamic UI copy, placeholders, tooltips, toasts, confirmation prompts, and empty/error states must be concise, natural English. Never translate content data (anime titles, local folder names, provider names `Samehadaku`/`Lendrive`, or subtitle labels like `Sub Indo`/`DualSubs`).
- **Pre-Render Data Normalization:**
  - **Formats:** `TV_SHORT` -> `TV Short`, `MOVIE` -> `Movie`, `SPECIAL` -> `Special`, `MUSIC` -> `Music` (never render raw underscores).
  - **Scores:** normalize `0–100` values to `0–10` with 1 decimal (`★ 7.7`).
  - **Inline separators:** use symmetrical `·` spacing (`margin: 0 5px`) across all metadata segments (Notifications, Spotlight, Detail, Movies, Download Hub).
  - **Scraper timestamps:** normalize Indonesian relative strings to English via `normalize_relative_time()` (`anibase/utils.py`) on backend and `formatRelativeTimeEn()` (`static/topbar-notifications.js`) on frontend.
  - **Keycaps:** render arrow keys as `←`/`→`/`↑`/`↓`, uppercase single letters, and split modifier combos into separate `<kbd>` elements (`Shift` + `S`, `Ctrl` + `←`).
- **Player Shortcuts (`anibase/constants.py` `DEFAULT_PLAYER_SHORTCUTS`):**
  - `aniskip` (Skip Intro / Outro) = `Shift+S`; `screenshot` (Capture Screenshot) = `S`.
  - Keyboard listeners in `static/player.js` must strictly validate modifier keys (`shiftKey`/`ctrlKey`/`altKey`/`metaKey`) so `Shift+S` and `S` never collide; legacy `("s","s")` configs auto-migrate in `anibase/utils.py`.
- **Single Source of Truth for Shared State:** Synchronize shared counters through one updater—e.g. `syncUnreadState()` in `static/topbar-notifications.js` drives `#notificationBadge` (navbar bell), `#epNotifCountBadge` (tab counter), and `#ongoingNotificationSummary` (`X unread · Y latest`) from `unreadOngoingCount` alone.

## 5. Surface Map (Locked v2 vs. Pending v1)

### Locked v2 Surfaces — Do NOT alter layout/styling unless explicitly requested

| Surface | Templates | CSS / JS | Backend Routes & Helpers |
| --- | --- | --- | --- |
| **Global Shell & Topbar** | `templates/base.html`, `templates/_desktop_titlebar.html` | `static/core.css`, `static/topbar.css`, `static/desktop-titlebar.css`, `static/page-transitions.js` | `anibase/web/helpers.py` |
| **Home** | `templates/index.html` | `static/home.css`, `static/home-motion.js`, `static/home-scatter.js` | `routes_pages.py` (`/`), `api/library_routes.py` |
| **Anime & Movie Detail** | `templates/anime.html` | `static/anime-redesign.css`, `static/movie-detail.css`, `static/anime-hero-motion.js` | `routes_pages.py` (`/anime/<anime_name>`, `/movie/<filename>`) |
| **Movies Index** | `templates/movies.html` | `static/movies-redesign.css`, `static/movies.js` | `routes_pages.py` (`/movies`), `api/media_routes.py` |
| **Player & Mini Player** | `templates/player.html`, `templates/_global_mini_player.html` | `static/player-redesign.css`, `static/player.js`, `static/global-mini-player.css`, `static/global-mini-player.js` | `routes_pages.py` (`/player/<anime_name>/<episode>`), `api/media_routes.py` |
| **Schedule** | `templates/schedule.html` | `static/schedule-redesign.css`, `static/schedule.js` | `routes_pages.py` (`/schedule`), `routes_api.py` (`/api/schedule-alerts`) |
| **Seiyuu** | `templates/seiyuu.html` | `static/seiyuu.css`, `static/seiyuu.js` | `routes_pages.py` (`/seiyuu/<int:staff_id>`) |
| **Studio** | `templates/studio.html` | `static/studio-redesign.css`, `static/studio.js`, `static/studio-canvas.js` | `routes_pages.py` (`/studio/<path:studio_name>`) |
| **Spotlight (`Ctrl+K`)** | `templates/_spotlight.html` | `static/spotlight.css`, `static/spotlight.js` | `routes_api.py` (`/api/search/spotlight`), `api/library_routes.py` |
| **Download Hub** | Injected via `base.html`/`anime.html` | `static/samehadaku-downloader.css`, `static/samehadaku-downloader.js` | `api/downloads_routes.py` (`/api/samehadaku/*`, `/api/lendrive/*`, `/api/ongoing-tracker/*`) |
| **Notifications Popover** | `templates/_topbar_notifications.html` | `static/topbar.css`, `static/topbar-notifications.js` | `api/downloads_routes.py` (`/api/ongoing-tracker/notifications*`), `/api/schedule-alerts` |
| **Match Folder Modal** | `templates/anime.html` | `static/core.css` (`.metadata-match-*`) | `routes_api.py` (`/api/anilist/search`, `/api/anime/metadata-match`) |
| **Keyboard Shortcuts** | `templates/player.html` (`#playerShortcutsModal`) | `static/player-redesign.css` (`.player-shortcuts-modal-*`) | `anibase/constants.py`, `anibase/utils.py`, `static/player.js` |
| **Error Pages** | `templates/anime_not_found.html`, `templates/external_anime_error.html` | `static/anime-not-found.css` | `routes_pages.py` |

### Remaining v1 Surfaces — Open for v2 Redesign

- **Settings:** `templates/settings.html`, `static/settings.css`, `static/settings.js` | `routes_pages.py` (`/settings`), `api/settings_routes.py`, `api/backup_routes.py`, `api/path_routes.py`.
- **About / Project Overview:** `templates/project-overview.html`, `static/about.css` | `routes_pages.py` (`/about`).
- **MAL Profile:** `templates/mal_profile.html`, `static/mal-profile.css` | `routes_pages.py` (`/profile`, `/mal/profile`), `api/tracking_routes.py`.
- **Secondary v1 Pages:** `templates/external_anime.html` (`static/external-anime.css`), `templates/setup.html` (`static/setup.css`), `templates/setup_loading.html` (`static/setup-loading.css`, `static/setup-loading.js`).

## 6. Agent Workflow

1. **Audit & Plan Read-Only First:** For any multi-file edit or page redesign, inspect templates, CSS, JS, and routes read-only and present a concise plan before writing code. Execute only approved scope.
2. **Clean Separation & Dead-Code Removal:** When redesigning a v1 surface, delete obsolete v1 CSS rules instead of layering overrides. Avoid inline `<script>` inside Jinja templates—extract to `static/*.js` and pass server data via `data-*` attributes.
3. **3-Theme & Automated Verification:** Confirm token parity and visual hygiene across **Dark Blue**, **Dark Green**, and **Dark Orange**, run `node --check` on touched JS, verify CSS brace balance, and run the relevant targeted `unittest` modules.
4. **Git Hygiene:** Stage explicit task files only; never stage unrelated working-tree changes or pre-existing deletions unless explicitly requested.
