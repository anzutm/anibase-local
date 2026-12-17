---
status: reference
baseline: 620b4ec
date: 2026-12-17
scope: full-project (backend, desktop shell, frontend templates/CSS/JS, storage/caches, build/release, repo hygiene)
---

# M13 — AniBase Local Global Project Audit & Improvement Roadmap

Comprehensive read-only audit of the entire **AniBase Local** repository at commit `620b4ec` (`APP_VERSION = "2.0.0"`), evaluating runtime health, `AGENTS.md` design & architecture compliance, security/CSP posture, storage/cache management, desktop shell maintainability, and build/release hygiene.

---

## 1. Executive Summary & Baseline Health

AniBase Local is in a **healthy, releasable state**: all v2 surfaces are live, the M1/M2 backend hardening items have been completed, and all automated checks pass cleanly.

### Automated Verification Baseline (`620b4ec`)

| Check | Result | Details |
| --- | --- | --- |
| `scripts/release_check.py --project-only` | **PASS (3/3)** | `py_compile` PASS; **717 unit tests PASS** (`OK (skipped=4)` in `112.68s`); project runtime assets PASS |
| JS syntax (`node --check static/js/*.js`) | **PASS (27/27)** | Zero syntax errors across all 27 ES6+ JS modules |
| CSS brace balance (`static/css/*.css`) | **PASS (22/22)** | Balanced `{` / `}` across all 22 stylesheets |
| Python bare `except:` scan (48 files) | **PASS (0)** | Zero bare `except:` statements in app or build scripts |
| `build_arch_linux.py` `REQUIRED_ASSETS` | **PASS (85/85)** | Zero missing assets |

### Codebase Scale

- **Backend & Scripts:** 48 Python files (`anibase/`, `main.py`, `tray_ui.py`, `scripts/`) + 39 `unittest` modules (`tests/`).
- **Frontend:** 19 Jinja2 templates (`templates/`), 22 CSS stylesheets (`static/css/`), 27 Vanilla JS modules (`static/js/`).

### Key Findings Summary

| Severity | Count | Core Themes |
| --- | --- | --- |
| **High** | 3 | 766 lines of inline `<script>` + inline `onclick`/`onerror`/`style` blocking strict CSP (`'unsafe-inline'`); Indonesian user-facing strings leaking in API/updater/tray responses; unbounded `SUBTITLE_CACHE` with no LRU/size cap |
| **Medium** | 6 | Dead legacy v1 `support-pages.css` loaded globally on every page; remaining v1 CSS tokens (`--surface-glass`, `--text`, `--primary-hover`, `--cyan`, `--bg2`); duplicated hardcoded surface/ink hexes in v2 stylesheets; 109 silent `except Exception: pass` blocks (74 in desktop shell); monolithic >1,300-LOC backend & frontend files; missing `?v=N` cache-busters on `plyr.css`/`plyr.js` |
| **Low** | 4 | Stale `"Inter font"` check message in `scripts/release_check.py`; exploratory `tools/probe_tenrai.py` tracked in repo; legacy `/clear_rpc` & `dispatch_discord_rpc_update()` compatibility paths; native Windows runtime verification still pending for Discord IPC/player/symlinks |

---

## 2. Verified Findings

### A. Templates, Inline Scripts & Security / CSP Posture

#### `G-01` [High] Large Inline `<script>` Blocks & Inline Handlers Violate `AGENTS.md` §4 and Force CSP `'unsafe-inline'`

- **Evidence:**
  - `templates/anime.html`: **725 lines** of executable inline `<script>` across 4 blocks (`L1069-L1105`, `L1107-L1691` [585 lines], `L1695-L1752` [58 lines], `L1761-L1805` [45 lines]), plus inline `style=` (`L859`) and 3 inline handlers (`L103` `onclick`, `L293` `onerror`, `L426` `onclick`).
  - `templates/player.html`: 2 executable inline `<script>` blocks (`L592-L622` [31 lines], `L624-L630` [7 lines]), inline `style="display: none;"` (`L565`), and inline `onclick="playInVLC()"` (`L90`).
  - `templates/base.html`: inline `<script>` (`L130-L132`) and inline `onclick` on Spotlight button (`L95`).
  - `templates/schedule.html`: inline `onclick="window.location.reload()"` (`L318`, `L323`).
  - `templates/movies.html` (`L332`), `templates/seiyuu.html` (`L44`, `L137`), `templates/studio.html` (`L270`, `L311`): inline `onerror="..."` handlers on poster `<img>` tags.
  - `anibase/web/helpers.py:1261-1262`: `Content-Security-Policy` is forced to allow `script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'` and `style-src 'self' 'unsafe-inline'`.
- **Root Cause:** Older v1/early-v2 templates kept page-controller JS and poster fallback handlers inline instead of extracting them to `static/js/*.js` with `data-*` attributes and delegated event listeners.
- **Impact:** Violates `AGENTS.md` §4, makes `anime.html` (1,835 lines) hard to maintain and impossible to lint with `node --check`, and prevents tightening CSP to drop `'unsafe-inline'` from `script-src`.
- **Recommendation:**
  1. Extract `templates/anime.html` inline JS into `static/js/anime-detail.js` (and `templates/player.html` / `templates/base.html` snippets into `player.js` / `desktop-shell.js`), passing Jinja values via `data-*` or `<script type="application/json">`.
  2. Replace inline `onclick=` with `data-action="..."` listeners and replace inline `onerror=` with a single capturing `error` listener (`document.addEventListener('error', ..., true)`) for `img[data-fallback-src]` / `.is-broken`.
  3. Once all executable inline scripts are removed, tighten `script-src` in `anibase/web/helpers.py:1261` (keeping `'wasm-unsafe-eval'` for SubtitlesOctopus WASM and nonces/hashes only if needed for `<script type="speculationrules">`).

#### `G-02` [Medium] Missing `?v=N` Cache-Busters on Plyr Assets

- **Evidence:**
  - `templates/player.html:32`: `<link rel="stylesheet" href="{{ url_for('static', filename='css/plyr.css') }}" />`
  - `templates/player.html:562`: `<script src="{{ url_for('static', filename='js/plyr.js') }}"></script>`
- **Impact:** `apply_cache_headers` (`anibase/web/helpers.py`) serves static assets with long cache lifetimes; unversioned URLs risk stale browser/WebView caches after Plyr upgrades.
- **Recommendation:** Append `?v=1` (or match the current player asset version) to both `plyr.css` and `plyr.js`.

---

### B. Language / UI Copy Compliance (`AGENTS.md` §4)

#### `G-03` [High] Indonesian User-Facing Strings Still Leaking in Desktop Shell, Updater, Tray, and Path Validation API

- **Evidence:**
  - `anibase/desktop/shell.py:706`: `"Ukuran dan posisi jendela desktop berhasil diatur ulang ke 1280x800 di tengah layar."` (returned by `/api/desktop/reset-window` and shown directly in Settings toast).
  - `anibase/desktop/updater.py`:
    - `L346`, `L635`: `"Paket ZIP otomatis untuk OS ini belum tersedia di rilis GitHub."`
    - `L529`: `f"AniBase berhasil diperbarui ke versi v{current_version}."`
    - `L661`: `"Belum ada release yang dipublikasikan di GitHub (HTTP 404)."`
    - `L912`: `f"Gagal mengunduh pembaruan (HTTP {resp.status_code})."`
    - `L919`, `L932`: `"Ukuran file pembaruan melebihi batas aman (650 MB)."`
  - `anibase/web/api/path_routes.py`:
    - `L37`: `"Path belum diatur"`
    - `L47`: `"Folder tidak ditemukan di disk atau drive belum terhubung"`
  - `tray_ui.py`:
    - `L936`, `L1269`: `f"AniBase sudah menggunakan versi terbaru (v{APP_VERSION})."`
- **Impact:** Violates `AGENTS.md` §4 ("English-only UI copy: labels, placeholders, tooltips, toasts, prompts, empty/error states, and backend-generated strings") and produces mixed Indonesian/English UI notifications.
- **Recommendation:** Translate all user-facing strings above to concise, plain English and add a targeted regression assertion in `tests/test_settings_paths.py` / `tests/test_desktop.py`.

---

### C. CSS Design System, Legacy v1 Tokens & 4-Theme Parity (`AGENTS.md` §2–§3)

#### `G-04` [Medium] Legacy `static/css/support-pages.css` Loaded Globally via `base.html` with 13 Banned v1 Tokens

- **Evidence:**
  - `templates/base.html` loads `static/css/support-pages.css` on **every** page.
  - `static/css/support-pages.css` contains 13 references to banned v1 tokens (`--surface-glass`, `--surface-glass-strong`, `--text`, `--text-secondary`, `--bg2`, `--cyan`, `--primary` at `L5–L9`, `L79`, `L88`, `L138`, `L151–L171`).
  - Selector usage audit shows **none** of `.schedule-page`, `.setup-body`, `.studio-fallback-notice`, `.studio-grid`, `.collection-glow`, `.collection-heading`, or `.play-hover-btn` are used anywhere in `templates/` or `static/js/`. Only `.support-page` (on `base.html` body class) and `.poster-overlay`/`.poster-card-meta` (already styled by `home.css`) still exist.
- **Impact:** Extra unused CSS parsed on every page load, potential specificity bleed onto `.poster-overlay`/`.poster-card-meta`, and continued dependence on legacy v1 CSS variables.
- **Recommendation:** Audit the remaining active rules (if any) in `support-pages.css`, migrate anything still needed into `core.css` using `--v2-*` tokens, remove the `<link>` from `templates/base.html`, and delete `static/css/support-pages.css`.

#### `G-05` [Medium] Remaining Legacy v1 CSS Tokens in `core.css`, `anime-redesign.css`, and `player-redesign.css`

- **Evidence:**
  - `static/css/core.css` (`L1489–L1642`, `.ui-back-btn`, `.ui-btn-secondary`, `.ui-search-input`, `.ui-filter-chip`, `.ui-sort-select`, `.ui-empty-state`): 9 uses of banned v1 tokens (`--surface-glass`, `--surface-glass-strong`, `--text`, `--text-secondary`), plus `--glass-border`.
  - `static/css/anime-redesign.css` (`L24`, `L41`, `L50`, `L59`): 4 uses of `var(--primary-hover, ...)`.
  - `static/css/player-redesign.css` (`L21`, `L43`, `L52`, `L61`): 4 uses of `var(--primary-hover, ...)`.
- **Impact:** Violates `AGENTS.md` §2 ("Legacy v1 tokens ... are banned in new work; migrate them away") and keeps v1 variable aliases alive in `core.css`.
- **Recommendation:** Migrate `.ui-*` helpers in `core.css` to `--v2-glass-bg`, `--v2-glass-bg-strong`, `--v2-glass-border`, `--v2-ink`, `--v2-muted`, and replace `var(--primary-hover, ...)` in `anime-redesign.css` / `player-redesign.css` with `var(--v2-accent-bright)` (only when editing those locked surfaces with user approval).

#### `G-06` [Medium] Duplicated Hardcoded Ink/Surface Hex Values Across v2 Stylesheets

- **Evidence:** Excluding `var(--v2-*, #fallback)` fallbacks, mask-image `#000`, and legitimate theme swatches in `setup.css`, raw hardcoded hex colors still appear in:
  - `static/css/player-redesign.css`: 72 raw hex occurrences (`#ffffff` 46×, `#000000` 4×, `#f4f4f5` 2×, `#09090b`, `#98a2b3`, `#041022`, plus semantic `#10b981`/`#f59e0b`/`#fbbf24`).
  - `static/css/anime-redesign.css`: 31 raw hex occurrences (including `--anime-ink: #f4f4f5`, `--anime-ink-dark: #09090b`, `--anime-muted: #98a2b3`, and per-theme `--anime-accent` re-declarations at `L17–L59` duplicating `core.css`).
  - `static/css/movies-redesign.css`: 26 raw hex occurrences (`#ffffff` 16×, `#0b0f14` 3×, `#0c1014` 2×, `#0a0e13`, `#151c24`).
  - `static/css/schedule-redesign.css`: 18 raw hex occurrences (`#ffffff` 12×, `#4ade80` 4×, `#0a0d11`).
  - `static/css/anime-not-found.css`: 10 raw hex occurrences (`#f4f4f5` 4×, `#ffffff` 4×, `#09090b`).
  - `static/css/global-mini-player.css`: 9 raw hex occurrences (`#ffffff` 4×, `#f4f4f5` 3×, `#fecaca`, `#090b0f`).
- **Impact:** Increases maintenance drift if `--v2-canvas`, `--v2-surface`, or `--v2-ink` ever change, and duplicates 4-theme accent blocks in `anime-redesign.css` / `player-redesign.css` instead of referencing `--v2-accent` / `--v2-accent-bright` from `core.css`.
- **Recommendation:** Consolidate page-scoped tokens (`--anime-ink`, `--player-ink`, `--gmp-ink`, etc.) to alias `var(--v2-ink)`, `var(--v2-ink-dark)`, `var(--v2-muted)`, `var(--v2-canvas)`, `var(--v2-surface)`, and `var(--v2-accent)` when touching those surfaces.

---

### D. Storage & Cache Management

#### `G-07` [High] `SUBTITLE_CACHE` Has No Size Quota or Automatic LRU Eviction

- **Evidence:**
  - `anibase/thumbnails.py` and `anibase/metadata.py` already implement cache size/eviction controls (`has_quota_or_lru=True`).
  - `anibase/subtitles.py` now deduplicates attached ASS fonts via a SHA-256 global pool (`_fonts/`), cutting redundant storage by ~85–90%, **but** `SUBTITLE_CACHE` still has no maximum disk budget or automatic LRU pruning (`has_quota_or_lru=False`).
- **Impact:** Over months of watching large anime libraries (especially fansubs with large `.ass` karaoke/typeset tracks and unique fonts), `cache/subtitles/` will grow indefinitely unless the user manually clears it from Settings.
- **Recommendation:** Add an opt-in or sensible default LRU quota for `SUBTITLE_CACHE` (e.g., `512 MB` default, configurable or wired to Settings) that evicts least-recently-used episode `.ass`/`.vtt` folders by `mtime`/`atime` and automatically calls `cleanup_orphan_subtitle_fonts()` afterward.

---

### E. Backend, Desktop Shell & Maintainability

#### `G-08` [Medium] High Concentration of Silent `except Exception: pass` Blocks in Desktop Shell (109 Total, 74 in Shell/Tray)

- **Evidence:** AST scan across all 48 Python files found **109** silent `except Exception: pass` blocks:
  - `tray_ui.py`: **39**
  - `anibase/desktop/shell.py`: **35**
  - `anibase/desktop/updater.py`: **7**
  - `anibase/utils.py`: **5**
  - `anibase/web/api/desktop_tracker_routes.py`: **4**
  - Remaining 19 spread across other modules.
- **Impact:** While many desktop/Qt/Win32/Wayland teardown guards legitimately swallow non-fatal errors, completely silent `pass` blocks hide subtle failures (e.g., tray icon load fallback, Chromium/WebKit launch fallbacks, window geometry persistence, updater cleanup) and make debugging user reports harder.
- **Recommendation:** Replace `pass` in non-trivial lifecycle/IPC/launcher paths inside `tray_ui.py`, `anibase/desktop/shell.py`, and `anibase/desktop/updater.py` with `app_log(..., level="DEBUG")` (rate-limited or guarded for shutdown) and narrow exception types (`OSError`, `ValueError`, `RuntimeError`) where appropriate.

#### `G-09` [Medium] Monolithic Files (>1,300 LOC) Increasing Cognitive Load & Merge Friction

- **Evidence (Top LOC files):**
  - **Backend:** `anibase/web/routes_pages.py` (2,081), `anibase/metadata.py` (1,935), `anibase/integrations/mal.py` (1,733), `tray_ui.py` (1,682), `scripts/build_arch_linux.py` (1,606), `anibase/scanner.py` (1,565), `anibase/utils.py` (1,431), `anibase/web/helpers.py` (1,354), `anibase/desktop/shell.py` (1,352), `anibase/desktop/updater.py` (1,349).
  - **Frontend:** `static/css/settings.css` (4,142), `static/js/player.js` (3,383), `static/js/settings.js` (3,041), `static/css/player-redesign.css` (2,873), `templates/settings.html` (2,049), `templates/anime.html` (1,835).
- **Impact:** Slower navigation, higher risk of unintended regressions during edits, and harder targeted testing.
- **Recommendation (incremental, zero-behavior-change splits when touching an area):**
  - `anibase/web/routes_pages.py` → split into `pages/library_pages.py`, `pages/media_pages.py`, `pages/discovery_pages.py` (mirroring the clean `anibase/web/api/*_routes.py` pattern).
  - `templates/anime.html` → drops from 1,835 LOC to ~1,100 LOC immediately once `G-01` extracts inline JS.
  - `static/js/player.js` → extract self-contained subsystems (`player-shortcuts.js`, `player-aniskip.js`, `player-subtitles.js`) without changing DOM IDs or global contracts.

---

### F. Build, Release & Repository Hygiene

#### `G-10` [Low] Stale `"Inter font"` Message in `scripts/release_check.py`

- **Evidence:** `scripts/release_check.py --project-only` outputs:
  `[PASS] project runtime assets - templates, Home motion, player ASS/WASM, Inter font, and licenses complete`
- **Impact:** Cosmetic inaccuracy — AniBase v2 uses offline `Neue Montreal` and `Noto Serif JP` (`AGENTS.md` §3).
- **Recommendation:** Update the label and asset check list in `scripts/release_check.py` to explicitly verify `static/fonts/neue-montreal/` and `static/fonts/Noto_Serif_JP/` and update the status string.

#### `G-11` [Low] Exploratory Probe Script Tracked in `tools/`

- **Evidence:** `git ls-files tools/` includes `tools/probe_tenrai.py` (a standalone one-off API feasibility probe) alongside genuine bundled runtime wrappers `tools/vlc` and `tools/zenity`.
- **Impact:** Minor clutter in a runtime-facing directory (`tools/`).
- **Recommendation:** Remove `tools/probe_tenrai.py` (or move to `scripts/dev/` if still needed for reference) so `tools/` strictly contains bundled runtime shims.

#### `G-12` [Low] Legacy Compatibility Paths Retained Post-M2

- **Evidence:**
  - `anibase/web/routes_api.py:382`: legacy `/clear_rpc` route alias.
  - `anibase/integrations/discord.py:564` (re-exported in `anibase/__init__.py:228` and `anibase/integrations/__init__.py:55`): `dispatch_discord_rpc_update()` compatibility wrapper.
- **Impact:** Minimal runtime cost, but adds surface area to maintain.
- **Recommendation:** Verify whether any external client or test still calls `/clear_rpc` or `dispatch_discord_rpc_update()`; if only legacy tests remain, schedule deprecation/removal for v2.1.

#### `G-13` [Low] Pending Native Windows Runtime Verification (Carryover from M2)

- **Evidence:** Windows cross-build packaging (`AniBase-v1.6.0-win64.zip` / `build_windows.py`) is verified on Linux, and unit tests mock Windows paths, but native Windows 10/11 runtime checks for Discord named-pipe IPC, external player launch (VLC/MPV), and symlink/junction handling remain open from `docs/m2-backend-fix-plan.md`.
- **Recommendation:** Run a quick manual smoke checklist on a native Windows machine (or VM) before tagging final `v2.0.0` GA: setup wizard, library scan, Plyr + ASS subtitle playback, VLC launch, Discord RPC, and 1-click updater.

---

## 3. Prioritized Improvement Roadmap

All recommendations strictly preserve the local-first Python/Flask/Jinja2/SQLite/Vanilla ES6+ stack, `--v2-*` 4-theme parity, and locked v2 visual layouts (unless explicitly approved for visual changes).

### Phase 1 — Quick Wins (Low Risk, High Compliance Impact)

1. **English-only copy cleanup (`G-03`):** Translate remaining Indonesian strings in `anibase/desktop/shell.py`, `anibase/desktop/updater.py`, `anibase/web/api/path_routes.py`, and `tray_ui.py` + add unit test assertions.
2. **Cache-buster & release-check polish (`G-02`, `G-10`, `G-11`):** Add `?v=1` to `plyr.css`/`plyr.js` in `templates/player.html`, update `scripts/release_check.py` font check/message to `Neue Montreal` + `Noto Serif JP`, and remove/archive `tools/probe_tenrai.py`.
3. **Retire dead `support-pages.css` (`G-04`):** Remove the global `<link>` in `templates/base.html` after confirming zero active selectors depend on it, and delete `static/css/support-pages.css`.

### Phase 2 — Storage & Security Hardening (Medium Effort, High Value)

4. **Subtitle cache LRU quota (`G-07`):** Add automatic LRU disk-cap enforcement (e.g., `512 MB` default) in `anibase/subtitles.py` + automatic orphan font cleanup + optional Settings display/control.
5. **Extract inline JS & handlers + tighten CSP (`G-01`):**
   - Extract `templates/anime.html` inline JS (725 lines) → `static/js/anime-detail.js`.
   - Extract `templates/player.html` & `templates/base.html` inline snippets and replace inline `onclick=`/`onerror=` with delegated listeners.
   - Tighten `Content-Security-Policy` in `anibase/web/helpers.py` to remove `'unsafe-inline'` from `script-src`.
6. **Desktop shell observability (`G-08`):** Replace silent `except Exception: pass` in key lifecycle/launcher/updater paths of `tray_ui.py`, `anibase/desktop/shell.py`, and `anibase/desktop/updater.py` with `DEBUG`-level logging.

### Phase 3 — Long-Term Maintainability & v2.0 GA Readiness (Incremental)

7. **Token hygiene on CSS (`G-05`, `G-06`):** Migrate `.ui-*` helpers in `core.css` off v1 tokens; consolidate duplicated `--anime-*` / `--player-*` hexes to `--v2-*` tokens (only with explicit approval when touching locked surfaces).
8. **Modular splits (`G-09`):** Split `anibase/web/routes_pages.py` into focused page modules and break `static/js/player.js` into cohesive sub-modules as features evolve.
9. **Native Windows smoke test & v2.0.0 GA checklist (`G-12`, `G-13`):** Verify native Windows runtime behaviors and decide deprecation timeline for `/clear_rpc`.
