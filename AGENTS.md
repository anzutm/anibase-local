# AGENTS.md — AniBase Local

Concise engineering & design guide for agents working in this repository. No other agent rule files exist; this file is the single source of truth.

## 1. Tech Stack, Structure & Commands

- **Stack:** Python 3, Flask (`create_app()` in `anibase/__init__.py`), Jinja2 (`templates/`), SQLite + FTS5 (`anibase/db.py`), Vanilla ES6+ JS & CSS (`static/`), Plyr video player (`static/plyr.js`), FFmpeg media/subtitle/thumbnail pipeline (`anibase/ffmpeg.py`, `anibase/thumbnails.py`, `anibase/subtitles.py`).
- **Entry Points:** `main.py` (web server), `tray_ui.py` (desktop tray wrapper), `anibase/web/routes_pages.py` (HTML routes), `anibase/web/routes_api.py` + `anibase/web/api/*.py` (`library_routes.py`, `media_routes.py`, `downloads_routes.py`, `settings_routes.py`, `tracking_routes.py`, `backup_routes.py`, `path_routes.py`, `desktop_tracker_routes.py`).
- **Integrations:** `anibase/integrations/` (AniList, MyAnimeList, Samehadaku, Lendrive, AniSkip, Discord RPC).
- **Run Dev Server:** `./run_server.sh` (or `.venv/bin/python main.py`) | **Tray:** `./run_tray.sh`.
- **Run Targeted Tests:** `.venv/bin/python -m unittest tests.<module> -v` (e.g., `tests.test_movie_player`, `tests.test_seo_meta`, `tests.test_shortcuts`, `tests.test_spotlight`, `tests.test_samehadaku`, `tests.test_settings_paths`). Prefer fast targeted test modules over the full suite.
- **JS/CSS Sanity:** `node --check static/<file>.js` for syntax; verify CSS brace balance and bump `?v=N` cache-busters in templates whenever editing static assets.

## 2. Theme Tokens (`static/core.css`)

All three themes switch via `:root` (Dark Blue default), `:root[data-theme="dark-green"]`, and `:root[data-theme="dark-orange"]`:

| Category | CSS Variables |
| --- | --- |
| **Canvas & Surface** | `--v2-canvas` (`#040607`), `--v2-surface` (`#0b0e11`), `--v2-glass-bg`, `--v2-glass-bg-strong`, `--v2-glass-border`, `--v2-container-max` (`1440px`) |
| **Unified Modal Glass** | `--v2-modal-backdrop` (`rgba(4,6,7,0.56)`), `--v2-modal-backdrop-blur` (`blur(6px)`), `--v2-modal-bg` (`rgba(10,13,17,0.76)`), `--v2-modal-blur` (`blur(28px) saturate(150%)`), `--v2-modal-border`, `--v2-modal-shadow` |
| **Ink & Text** | `--v2-ink` (`#f4f4f5`), `--v2-ink-dark` (`#09090b`), `--v2-muted` (`#98a2b3`) |
| **Active Accent** | `--v2-accent`, `--v2-accent-bright`, `--v2-accent-soft`, `--v2-accent-border` (Blue `#3b82f6`/`#60a5fa`, Green `#10b981`/`#34d399`, Orange `#f59e0b`/`#fbbf24`) |

**Strict Rule:** NEVER hardcode accent or surface hex/rgba colors in CSS, inline HTML, or JS templates. Always consume the `--v2-*` tokens above.

## 3. AniBase v2 Design System & Anti-AI-Slop Rules

- **Typography & Canvas:** Offline `Neue Montreal` (`--font-sans`), `font-variant-numeric: tabular-nums` on all clocks, scores, counters, durations, and countdowns. Obsidian `#040607` canvas with subtle SVG film grain and consistent horizontal margins `clamp(24px, 4.5vw, 64px)`.
- **Glass Discipline:** Modals/popovers MUST use `--v2-modal-*` tokens so background text never bleeds through. Never nest `backdrop-filter` or `opacity`/`animation` fill-modes on a parent wrapping a glass card (put backdrop blur on a sibling element or `::before` to avoid CSS Backdrop Root bugs in Zen Browser/Gecko & Chromium).
- **Borderless Editorial Hygiene:** No box-in-box nesting, no capsule/pill spam, no stacked horizontal dividers (prefer whitespace + subtle dark-glass hover). Use accent micro-dots (`•`) **only** on top-level modal/page eyebrows and genuine `LIVE NOW` indicators. Never use OS emojis as UI icons—always use crisp inline SVGs.
- **Control Hierarchy:** Primary CTA = solid off-white (`#f4f4f5`, dark ink); Secondary = subtle dark glass / ghost; Close (`×`) = borderless ghost (no thick circle); `Back` buttons = unified `14×14` left chevron SVG (`<polyline points="15 18 9 12 15 6"/>`, `stroke-width="2.2"`).
- **Defensive CSS:**
  - Poster/thumbnail frames: `overflow: hidden`, `font-size: 0; color: transparent` on `<img>`, plus `onerror` fallback / `.is-broken` obsidian placeholder so raw `alt` text never overflows.
  - Long text: `min-width: 0` on flex/grid children + `text-overflow: ellipsis` or `-webkit-line-clamp`.
  - Sticky toolbars: opaque `#040607` top mask covering the gap under the floating navbar so scrolled rows never leak above the bar.
  - Right-aligned numbers/countdowns: fixed grid track width + `white-space: nowrap` + `text-align: right`.

## 4. Data, Language & Interaction Conventions

- **100% English UI:** All static/dynamic copy, placeholders, tooltips, toasts, and error states must be concise, natural English. Do not translate content data (anime titles, local folder names, provider names `Samehadaku`/`Lendrive`, or subtitle tags like `Sub Indo`/`DualSubs`).
- **Pre-Render Data Normalization:**
  - Media formats: `TV_SHORT` -> `TV Short`, `MOVIE` -> `Movie`, `SPECIAL` -> `Special`, `MUSIC` -> `Music` (no raw underscores).
  - Ratings: normalize `0–100` scores to `0–10` (`★ 7.7`, 1 decimal).
  - Metadata separators: symmetrical `·` spacing (`margin: 0 5px`) across all inline metadata segments.
  - Relative scraper timestamps: normalize Indonesian strings to English via `normalize_relative_time` (`anibase/utils.py`) and `formatRelativeTimeEn` (`static/topbar-notifications.js`).
  - Keycaps: render arrows as `←`/`→`/`↑`/`↓`, uppercase single letters, and split modifier combos into separate `<kbd>` caps (`Shift` + `S`).
- **Player Shortcuts:** Default `Skip Intro / Outro` = `Shift+S`, `Capture Screenshot` = `S`. Keyboard handlers must strictly check modifier state so `Shift+S` and `S` never collide (legacy `("s","s")` auto-migrates in `anibase/utils.py`).
- **Single Source of Truth:** Shared UI state (e.g., navbar bell badge `#notificationBadge`, tab badge `#epNotifCountBadge`, and popover footer `X unread · Y latest`) must read from one unified state updater (`syncUnreadState()`).

## 5. Surface Map (Locked vs. Pending v2)

### Locked v2 Surfaces (Do NOT alter layout/styling unless explicitly requested)
- **Global Shell & Topbar:** `templates/base.html`, `static/core.css`, `static/topbar.css`, `static/page-transitions.js`
- **Desktop Titlebar & Error Pages:** `templates/_desktop_titlebar.html`, `static/desktop-titlebar.css`, `templates/anime_not_found.html`, `templates/external_anime_error.html`, `static/anime-not-found.css`
- **Home:** `templates/index.html`, `static/home.css`, `static/home-motion.js`, `static/home-scatter.js`
- **Anime & Movie Detail:** `templates/anime.html`, `static/anime-redesign.css`, `static/movie-detail.css`, `static/anime-hero-motion.js`
- **Movies Index:** `templates/movies.html`, `static/movies-redesign.css`, `static/movies.js`
- **Player & Global Mini Player:** `templates/player.html`, `static/player-redesign.css`, `static/player.js`, `templates/_global_mini_player.html`, `static/global-mini-player.css`, `static/global-mini-player.js`
- **Schedule (Split Broadcast Desk):** `templates/schedule.html`, `static/schedule-redesign.css`, `static/schedule.js`
- **Spotlight (`Ctrl+K`):** `templates/_spotlight.html`, `static/spotlight.css`, `static/spotlight.js`
- **Download Hub:** `static/samehadaku-downloader.css`, `static/samehadaku-downloader.js`, `anibase/web/api/downloads_routes.py`
- **Notifications Popover:** `templates/_topbar_notifications.html`, `static/topbar-notifications.js`, `static/topbar.css`
- **Match Folder & Keyboard Shortcuts Modals:** `static/core.css` (`.metadata-match-*`), `templates/player.html` + `static/player-redesign.css` (`.player-shortcuts-modal-*`)

### Remaining v1 Surfaces (Open for Redesign)
- **About / Project Overview:** `templates/project-overview.html`, `static/about.css`
- **Settings:** `templates/settings.html`, `static/settings.css`, `static/settings.js`
- **MAL Profile:** `templates/mal_profile.html`, `static/mal-profile.css`
- **Secondary Pages:** `templates/external_anime.html` (`static/external-anime.css`), `templates/seiyuu.html` (`static/seiyuu.css`), `templates/studio.html` (`static/studio-redesign.css`), `templates/setup.html` (`static/setup.css`), `templates/setup_loading.html` (`static/setup-loading.css`)

## 6. Agent Workflow

1. **Audit & Plan First:** For multi-file tasks or page redesigns, inspect existing templates/CSS/JS read-only and present a concise plan before editing. Execute only approved scope.
2. **Keep CSS Clean:** Delete dead legacy CSS rules when replacing a v1 surface; keep inline JS out of Jinja templates (use external `static/*.js` with `data-*` attributes).
3. **Verify Across All 3 Themes:** Confirm visual & token parity in Dark Blue, Dark Green, and Dark Orange, then run targeted `unittest` modules and `node --check`.
4. **Git Hygiene:** Stage only explicit task files; never commit unrelated working-tree changes or pre-existing deletions unless asked.
