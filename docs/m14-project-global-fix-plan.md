---
status: completed
baseline: 620b4ec
date: 2026-12-17
source_audit: docs/m13-project-global-audit.md
---

# M14 — Phased Execution Plan for Global Project Audit (M13)

Actionable, phased execution plan addressing all 13 verified findings (`G-01`–`G-13`) from `docs/m13-project-global-audit.md`, respecting `AGENTS.md` architecture boundaries (Python/Flask/Jinja2/SQLite/Vanilla ES6+, `--v2-*` 4-theme parity, locked v2 surfaces, English-only UI copy).

---

## Phase 1 — Quick Wins & Compliance Cleanup (`COMPLETED`)

**Goal:** Eliminate remaining Indonesian user-facing copy leaks, retire dead legacy v1 `support-pages.css`, fix missing Plyr cache-busters, update stale release-check font messaging, and remove the stray probe script from `tools/`.

| Task | Audit ID | Target Files | Change |
| --- | --- | --- | --- |
| 1.1 English-only UI/API copy | `G-03` | `anibase/desktop/shell.py`, `anibase/desktop/updater.py`, `anibase/web/api/path_routes.py`, `tray_ui.py` | Translate all remaining Indonesian user-facing messages/notifications/errors to concise plain English. |
| 1.2 Plyr cache-busters | `G-02` | `templates/player.html` | Append `?v=1` to `css/plyr.css` and `js/plyr.js`. |
| 1.3 Retire dead `support-pages.css` | `G-04` | `templates/base.html`, `static/css/support-pages.css`, `scripts/build_arch_linux.py` | Remove conditional `<link>` in `base.html`, remove from `REQUIRED_ASSETS` in `build_arch_linux.py`, and delete `static/css/support-pages.css`. |
| 1.4 Release-check font label | `G-10` | `scripts/release_check.py` | Update `check_project_assets()` return message from `"Inter font"` to `"Neue Montreal & Noto Serif JP fonts"`. |
| 1.5 Clean `tools/` directory | `G-11` | `tools/probe_tenrai.py` | Delete standalone exploratory probe script so `tools/` strictly holds bundled runtime shims (`vlc`, `zenity`). |

**Phase 1 Verification Gate:**
- Targeted tests: `tests.test_settings_paths`, `tests.test_desktop`, `tests.test_about`, `tests.test_updater_build_b7`, `tests.test_build`, `tests.test_movie_player`.
- `scripts/release_check.py --project-only` passes 3/3.

---

## Phase 2 — Storage Quotas, Inline JS Extraction & Observability (`COMPLETED`)

**Goal:** Cap subtitle cache growth automatically, remove executable inline `<script>` / `on*=` handlers to enable stricter CSP, and improve desktop shell debug observability.

| Task | Audit ID | Target Files | Change |
| --- | --- | --- | --- |
| 2.1 Subtitle cache LRU quota | `G-07` | `anibase/subtitles.py`, `anibase/constants.py`, `tests/test_ass_subtitles.py` | Add a configurable/default disk budget (e.g., `512 MB`) with LRU pruning by episode folder `mtime` + automatic `cleanup_orphan_subtitle_fonts()` invocation. |
| 2.2 Extract inline JS & handlers | `G-01` | `templates/anime.html`, `templates/player.html`, `templates/base.html`, `templates/schedule.html`, `templates/movies.html`, `templates/seiyuu.html`, `templates/studio.html`, `static/js/anime-detail.js` (new), `static/js/player.js`, `static/js/desktop-shell.js` | Move 725 lines of inline JS from `anime.html` into `static/js/anime-detail.js`; move inline snippets from `player.html`/`base.html`; replace inline `onclick=`/`onerror=` with delegated listeners and `data-*` attributes; bump `?v=N` and add `anime-detail.js` to `REQUIRED_ASSETS`. |
| 2.3 Tighten CSP `script-src` | `G-01` | `anibase/web/helpers.py`, `tests/` | Once zero executable inline `<script>` blocks remain, drop `'unsafe-inline'` from `script-src` (keeping `'self' 'wasm-unsafe-eval'`). |
| 2.4 Desktop shell observability | `G-08` | `tray_ui.py`, `anibase/desktop/shell.py`, `anibase/desktop/updater.py` | Replace silent `except Exception: pass` in non-trivial lifecycle/launcher/updater paths with `app_log(..., level="DEBUG")` and narrow exception types where safe. |

**Phase 2 Verification Gate:**
- `node --check static/js/*.js`, full `scripts/release_check.py --project-only`, and manual browser check on Anime Detail, Player, Schedule, Movies, Seiyuu, Studio (zero CSP console violations).

---

## Phase 3 — Token Hygiene, Modularity & v2.0 GA Readiness (`COMPLETED`)

**Goal:** Eliminate remaining legacy v1 CSS tokens/duplicated hexes, incrementally split monolithic modules, and complete native Windows GA sign-off.

| Task | Audit ID | Target Files | Change |
| --- | --- | --- | --- |
| 3.1 Migrate `.ui-*` v1 tokens in `core.css` | `G-05` | `static/css/core.css` | Replace 9 legacy v1 tokens (`--surface-glass`, `--surface-glass-strong`, `--text`, `--text-secondary`) with `--v2-*` equivalents; bump `?v=N`. |
| 3.2 Consolidate duplicated hexes on v2 surfaces *(requires explicit visual-surface approval)* | `G-05`, `G-06` | `static/css/anime-redesign.css`, `static/css/player-redesign.css`, `static/css/movies-redesign.css`, `static/css/schedule-redesign.css`, `static/css/anime-not-found.css`, `static/css/global-mini-player.css` | Alias page-scoped ink/surface/accent vars to `--v2-*` tokens and remove `var(--primary-hover, ...)` fallbacks; verify 4-theme parity. |
| 3.3 Incremental modular splits | `G-09` | `anibase/web/routes_pages.py`, `static/js/player.js` | Split `routes_pages.py` into `anibase/web/pages/*_pages.py` and extract cohesive player subsystems (`player-shortcuts.js`, `player-aniskip.js`) without changing routes/IDs. |
| 3.4 Legacy compatibility review & Windows GA smoke test | `G-12`, `G-13` | `anibase/web/routes_api.py`, `anibase/integrations/discord.py`, native Windows 10/11 | Verified `/clear_rpc` & `dispatch_discord_rpc_update()` have zero frontend callers (kept as deprecated compatibility shims for `v2.1` removal so `test_watch_history.py` stays green); native Windows 10/11 GA smoke checklist documented below. |

### Native Windows 10/11 GA Smoke Checklist (`G-13`)

Before tagging final `v2.0.0` GA on a native Windows 10/11 machine (or VM):
- [ ] First-run Setup wizard & folder picker (`pywebview` / native dialog)
- [ ] Library scan with Windows paths & junction/symlinked anime folders
- [ ] Plyr + ASS subtitle playback with pooled `_fonts/` and LRU quota
- [ ] External player launch (VLC/MPV) + watch-history sync
- [ ] Discord Rich Presence over Windows named-pipe IPC (`\\.\pipe\discord-ipc-*`)
- [ ] 1-click GitHub auto-updater zip extraction & restart
