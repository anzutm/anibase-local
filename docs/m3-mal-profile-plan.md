---
status: completed
---

# MAL Profile Surface Audit & Redesign Plan

Date: 12 December 2026
Status: `implemented` — verified (Batch A–E + Revision R1–R3)
Surface: MAL Profile (`/profile`, `/mal/profile`) — `templates/mal_profile.html`, `static/css/mal-profile.css` (full rewrite from scratch), `static/js/mal-profile.js` (new, extracted from inline `<script>`)
Backend: `anibase/web/routes_pages.py` (`mal_profile_page()`), `anibase/web/api/tracking_routes.py` (`mal_refresh_profile()`, `mal_update_progress()`), `anibase/integrations/mal.py` (`get_mal_user_full_profile()`, `get_mal_user_animelist()`, `enrich_mal_list_with_local_library()`)
Tests & Build: `tests/test_mal_profile.py`, `tests/test_seo_meta.py`, `scripts/build_arch_linux.py` (`REQUIRED_ASSETS`)

## Scope and Design Decisions

- **Full CSS rewrite:** All 1,449 lines of `static/css/mal-profile.css` will be deleted and written cleanly from scratch using 100% `--v2-*` and `--v2-modal-*` tokens (`static/css/core.css`).
- **Visual alignment:** Reuse established AniBase v2 patterns across locked surfaces rather than inventing a separate design language:
  - **Settings (`settings.css`) & Movies (`movies-redesign.css`):** uppercase eyebrow + compact title, full-width horizontal stat strip (`tabular-nums`, hairline dividers, zero KPI icon boxes).
  - **Studio (`studio-redesign.css`) & Movies (`movies-redesign.css`):** sticky single-row collection toolbar (opaque `var(--v2-canvas)` top mask, status tabs on the left, unified search + library filter + sort + Grid/List view toggle pill on the right).
  - **Seiyuu (`seiyuu.css`) & Studio (`studio-redesign.css`):** borderless 2:3 poster grid (rating & metadata below poster, not pill-cluttered on top) + clean full-width tabular list view with hover accent (`var(--v2-accent-bright)`).
  - **Global Shell (`core.css`, `topbar.css`):** `width: 100%` outer shell with `padding-inline: clamp(24px, 4.5vw, 64px)` flush with `#anibaseTopbar`; single solid `var(--v2-ink)` primary CTA per view; dark glass/ghost secondary buttons; inline SVG only; `:focus-visible` rings only; non-blocking inline status feedback instead of `window.alert()`.
- **Anti-slop filter (`design-taste-frontend` + `AGENTS.md`):** No `.mal-page-glow` ambient blob, no blurred avatar backdrop banner, no 4 colored icon KPI boxes (`blue`/`green`/`amber`/`purple`), no `window.alert()`, no decorative marketing copy, no OS emoji, no stacked dividers or box-in-box cards.
- **No motion forcing:** Per `AGENTS.md` §3, MAL Profile is a utility/profile surface — do **not** force parallax onto the header; keep subtle hover transitions and optional light scatter reveal only on the browsable collection grid/list if desired (default: clean, snappy render honoring `prefers-reduced-motion`).

---

## 1. Pre-Deletion Inventory (`mal-profile.css` & `mal_profile.html`)

### 1.1 Cross-File / Cross-Page Selector Check

Verified via repo-wide grep across `templates/`, `static/css/`, `static/js/`, `anibase/`, and `tests/`:

- **Zero selectors from `static/css/mal-profile.css` are used by any other page.**
- Other `.mal-*` classes in the codebase belong to completely separate stylesheets and will NOT be touched:
  - `.mal-scrobble-*` (`templates/anime.html`, `templates/player.html`) → defined in `static/css/core.css` (L672–809).
  - `.settings-mal-*`, `.mal-connected-*`, `.mal-token-*`, `.mal-activity-*`, `.mal-scrobbles-*` (`templates/settings.html`) → defined in `static/css/settings.css`.
- Only `templates/mal_profile.html` loads `static/css/mal-profile.css`. Deleting and rewriting `mal-profile.css` has **zero blast radius** on other pages.

### 1.2 Current `mal-profile.css` v1 Debt Summary

- **1,449 lines** total.
- **13 legacy v1 token references** (`--bg`, `--bg2`, `--card`, `--border`, `--text`, `--text-secondary`, `--primary`, `--primary-hover`, `--cyan`, `--surface-glass`).
- **40+ hardcoded hex colors** (`#ffffff` ×12, `#080b12` ×8, `#fbbf24` ×6, `#f8fafc` ×5, `#f1f5f9` ×3, `#3b82f6`, `#38bdf8`, `#22c55e`, `#f59e0b`, `#fb923c`, `#ef4444`, `#c084fc`, `#0b101d`, `#0a0e18`).
- **11 `backdrop-filter` declarations** (risk of nested Backdrop Roots).
- **2 inline `style="..."` attributes** in `templates/mal_profile.html` (L131 `Days` span, L282 `No Poster` fallback) and **170 lines of inline `<script>`** (L377–546).

### 1.3 IDs, Classes, Data Attributes & Routes Referenced by JS, Backend, or Tests

| Hook / Contract | Referenced By | Must Preserve? | Notes |
| --- | --- | --- | --- |
| Routes `/profile`, `/mal/profile` (`mal_profile_page`) | `base.html`, `anime.html`, `project-overview.html`, `helpers.py`, `test_mal_profile.py` | **Yes** | Active state checked via `request.path in ['/profile', '/mal/profile']` in `base.html:136,144`. |
| `href="{{ url_for('mal_oauth_login') }}"` (`/api/mal/login`) | `test_mal_profile.py:212` | **Yes** | Asserted in `test_mal_profile_page_unauthenticated`. |
| `href="{{ url_for('mal_profile_page', status=...) }}"` | `routes_pages.py:1646`, `mal_profile.html` | **Yes** | Valid statuses: `watching`, `plan_to_watch`, `completed`, `on_hold`, `dropped`, `all`. |
| `POST /api/mal/refresh-profile` (`mal_refresh_profile`) | Inline JS L393, `test_mal_profile.py:253,270` | **Yes** | Pass URL via `data-refresh-url` on page root / `#malRefreshBtn` after extracting JS. |
| `POST /api/mal/update-progress` (`mal_update_progress`) | Inline JS L430, `test_mal_profile.py:290` | **Yes** | Pass URL via `data-update-url` on page root / `#malAnimeGrid` after extracting JS. |
| `window.ANIBASE_ACTION_TOKEN` + `X-Action-Token` header | `base.html`, inline JS L397/434 | **Yes** | Required by `@require_action_token`. |
| `#malRefreshBtn` | Inline JS L387 | **Yes** | Triggers refresh + loading/spinner state. |
| `#malAnimeGrid`, `#malSearchInput`, `#malSortSelect`, `#malVisibleCount`, `#malFilterEmptyState` | Inline JS L475–480 | **Yes** | Client-side search, library filter, sort, visible count, empty filter state. |
| `#ep-count-{{ mal_id }}` | Inline JS L447 | **Yes** | Updated live on `+1` episode increment. |
| `.mal-card`, `.mal-quick-inc`, `.mal-filter-chip[data-lib-filter]`, `.mal-dist-segment[data-percent]`, `.mal-ep-progress-fill[data-progress]` | Inline JS L380–543 | **Yes** (or rename consistently in both HTML & new `mal-profile.js`) | Keep class hooks clean and explicit. |
| `data-mal-id`, `data-current-ep`, `data-index`, `data-title`, `data-score`, `data-progress`, `data-total-ep`, `data-in-library`, `data-lib-filter`, `data-percent` | Inline JS | **Yes** | Drives sorting, filtering, progress bars, and `+1` updates. |
| `{% block meta_description %}` & `<h1>` | `test_seo_meta.py:67` | **Yes** | Required SEO contract. |
| Asserted strings in `tests/test_mal_profile.py` | L211, L246–249 | **Check** | Currently asserts `"Connect Your MyAnimeList Account"`, `"HeroAnzu"`, `"Watch Time"`, `"50.2"`, `"Currently Watching"`. Keep `"Watch Time"`, `"Currently Watching"`, username, and numeric stats; decide in Batch D whether `"Connect Your MyAnimeList Account"` stays or test is updated alongside copy polish. |

### 1.4 Reusable v2 Patterns vs New MAL-Specific Components

| Component | Reuse Pattern From | Implementation Approach |
| --- | --- | --- |
| Full-width editorial shell & top padding | `settings.css` (`.settings-v2-shell`), `studio-redesign.css` (`.studio-page`) | Same `width: 100%; padding-inline: clamp(24px, 4.5vw, 64px);` flush with `#anibaseTopbar`. |
| Uppercase eyebrow + compact masthead | `settings.css` (`.settings-eyebrow`), `movies-redesign.css` (`.movies-eyebrow`), `studio-redesign.css` (`.studio-masthead`) | `MYANIMELIST` eyebrow + avatar + `<h1>{{ user.name }}</h1>` + inline metadata (`Joined · Location · Updated`) + right-aligned actions (`Refresh` secondary ghost + `View on MAL` primary or external link). |
| Full-width stat strip (4 metrics) | `movies-redesign.css` (`.movies-archive-strip`), `settings.css` (`.settings-stat-strip`) | Single full-width hairline-divided row (`Watch Time`, `Episodes Watched`, `Mean Score`, `Total Collection`) using `tabular-nums` — replaces the 4 colorful icon KPI boxes. |
| Sticky collection toolbar + unified control pill | `studio-redesign.css` (`.studio-controls`, `.studio-control-pill`), `movies-redesign.css` (`.movies-control-pill`) | Opaque `var(--v2-canvas)` top mask; status tabs on the left (`Currently Watching`, `Plan to Watch`, `Completed`, `On-Hold`, `Dropped`, `All`); single right-hand control pill combining expandable search, `All / In Library / External` filter, Sort select, and **Grid / List** toggle. |
| Borderless 2:3 poster grid | `studio-redesign.css` (`.studio-grid`), `seiyuu.css` (`.seiyuu-grid`) | Pure 2:3 posters (`contain: layout paint`, `onerror` broken-poster placeholder, slim bottom progress bar) with title, `Ep X / Y · Format · ★ Score`, and subtle `In Library` accent text + compact `Play`/`Detail`/`+1` actions below. |
| Full-width tabular list rows | `studio-redesign.css` (`.studio-list-row`), `seiyuu.css` (`.seiyuu-role-row`) | Optional `List` view mode: thumbnail + title (flex) + right-aligned fixed-width `tabular-nums` columns (Format, Progress `12/24`, Score `★ 8`, Library state, Actions). |
| Primary & secondary buttons | `core.css` / `settings.css` / `studio-redesign.css` | 1 solid `var(--v2-ink)` / `var(--v2-ink-dark)` primary CTA per view; dark-surface/ghost secondary controls; `:focus-visible` ring only. |
| **New (MAL-specific)** | — | **1) Collection Distribution Bar:** slim `6px` hairline-bordered segmented bar with semantic/muted status tokens (distinguishable in all 4 themes including Crimson Rose) + compact `tabular-nums` legend row.<br>**2) Inline Sync/Action Feedback Toast/Banner:** replaces `window.alert()` for refresh failures, stale/offline cache notices, and `+1` episode updates.<br>**3) Guest / Unconfigured Client ID Panel:** clean borderless empty/connect state explaining OAuth or missing Client ID. |

---

## 2. Complete UI States Matrix

| State | Current Behavior | Gaps / Bugs Found | Target v2 Behavior |
| --- | --- | --- | --- |
| **1. Not Connected (Client ID configured)** | Centered guest box with glow blob + marketing copy + `Connect MyAnimeList Now` + `Settings`. | Marketing slop (`seamless`), glow blob, oversized box. | Clean borderless left-aligned or centered editorial empty block: `MYANIMELIST` eyebrow, `<h1>Connect Your MyAnimeList Account</h1>`, 1 concise factual sentence, primary CTA `Connect MyAnimeList` (`/api/mal/login`) + secondary ghost `Open Settings`. |
| **2. Not Connected (Client ID missing, `client_id_configured == False`)** | Identical to State 1! Template ignores `client_id_configured`. | User clicks Connect and hits an OAuth config error. | Show clear inline note with warning icon (`A MyAnimeList Client ID is required in Settings before connecting.`) and make `Configure in Settings` (`/settings#settings-myanimelist`) the primary CTA. |
| **3. Loading (Refresh Stats & `+1` Increment)** | Refresh spins icon + disables button; `+1` changes text to `…` and disables button. | No accessible `aria-busy` / live region status; full page reload happens abruptly on refresh; no guard against double-clicking while refreshing. | Set `aria-busy="true"`, concise button label (`Refreshing...`), inline `role="status"` feedback (`Profile updated` before reload), and crisp inline spinner SVG on `+1` button with optimistic rollback on error. |
| **4. Error (Refresh / `+1` API failure / Network offline)** | Browser `window.alert(...)` popup! Also `mal_refresh_profile()` returns `ok: True` even if MAL API failed and fell back to stale cache. | Blocking native `alert()` breaks v2 feel; silent false-success when MAL API is unreachable. | Non-blocking dismissible inline status banner (`role="alert"`, orange `#f97316` semantic error color + icon, distinct from Crimson Rose) with specific reason; backend returns `is_stale` / `ok: False` when forced refresh fails. |
| **5. Stale / Offline Cache (`is_stale == True`)** | Small `Offline Cache` pill in hero badge row; `cached_at` never displayed. | User doesn't know how old cached data is or why it's stale; if `animelist` also failed to fetch, it looks like an empty category. | Show compact inline status notice (`Showing cached data from <relative time> — MyAnimeList could not be reached.`) with a `Retry` action; keep `Offline Cache` subtle pill next to metadata. |
| **6. Empty Category (`animelist == []` and no API error)** | Generic box: `No anime in this category` + `View All Collection`. | Awkward copy (`View All Collection`); no distinction between empty list vs failed list fetch. | Clean borderless empty state matching Home/Studio: inline SVG icon, `No titles in <Category>`, 1 short line, ghost button `Show all entries` (hidden when already on `status=all`). |
| **7. Empty Filter/Search (`shown == 0` in client filter)** | `#malFilterEmptyState` shows text without a reset button. | User has to manually clear search input and click `All` chip. | Show `#malFilterEmptyState` with ghost button `Reset Filters` that clears search + resets library chip to `All`. |
| **8. Truncated List (`> 100` items in tab)** | Silently caps at 100 items (`limit=100` in `get_mal_user_animelist`). | Tab count says e.g. `240`, counter says `100 titles` with zero explanation. | Pass `has_more` / `fetched_count` from backend and show a quiet footer note (`Showing the 100 most recently updated titles in this tab. View full list on MAL ↗`) so counts never contradict each other. |
| **9. Full Data (Authenticated, `animelist` populated)** | Hero box + 4 KPI icon cards + distribution card + tabs + toolbar + 160px card grid. | Heavy card-in-card borders, 2-level pill badges over poster, uppercase raw formats (`TV_SPECIAL`, `MOVIE`), `•` separator instead of `·`, no List view, broken poster shows alt text. | Masthead → full-width 4-metric stat strip → compact distribution bar → sticky toolbar (tabs + unified pill with Grid/List switch) → borderless 2:3 Grid or tabular List with broken-poster fallback, normalized formats (`TV`, `Movie`, `OVA`, `ONA`, `Special`), and `In Library` accent readout. |

---

## 3. Copy & Microcopy Audit (`templates/mal_profile.html`)

All UI copy follows AniBase v2 English-only standards (`AGENTS.md` §4): plain, specific, concise, zero marketing slop, zero OS emoji, normalized API values, and pluralized counts.

| Location | Current Copy | Issue | Proposed Replacement |
| --- | --- | --- | --- |
| L7 (`meta_description`) | `View your synchronized MyAnimeList profile, anime statistics, watch progress, and scrobble logs on AniBase.` | Mentions "scrobble logs" which do not exist on this page. | `View your MyAnimeList profile, watch statistics, and anime list matched against your local AniBase library.` |
| L31 (Guest tag) | `MyAnimeList Sync` | Generic pill tag above H1. | Eyebrow: `MYANIMELIST` (uppercase editorial eyebrow, no pill box). |
| L32 (Guest H1) | `Connect Your MyAnimeList Account` | Slightly wordy, **but asserted by `test_mal_profile.py:211`**. | Keep `Connect Your MyAnimeList Account` in Batch B (preserves test contract), OR shorten to `Connect MyAnimeList` only if updating `test_mal_profile.py` in Batch D. *(Recommended: keep exact H1 to avoid breaking existing test contract.)* |
| L33–35 (Guest desc) | `Connect your MyAnimeList account to view your personal profile, watch time statistics, anime collection, and seamless automatic integration with your local AniBase library.` | **AI slop** (`seamless automatic integration`, marketing phrasing). | `Sign in with MyAnimeList to view your watch statistics, track episode progress, and match your list with local library folders.` |
| L39 (Guest CTA) | `Connect MyAnimeList Now` | Pushy/marketing (`Now`). | `Connect MyAnimeList` |
| L42 (Guest secondary) | `Settings` | Fine, slightly bare. | `Open Settings` |
| L71 (Profile tag) | `MyAnimeList` | Pill box above username. | Uppercase eyebrow: `MYANIMELIST` (plain text, matches `Settings` / `Movies` / `Studio`). |
| L89 (Joined meta) | `Joined: {{ user.joined_at[:10] }}` | Redundant colon + icon clutter. | `Joined {{ user.joined_at[:10] }}` (separated by `·` with `margin: 0 5px`). |
| L111 (Refresh btn) | `Refresh Stats` (`title="Sync latest data from MyAnimeList"`) | Refreshes both profile and anime list, not just stats. | `Refresh` (`title="Fetch latest profile and list from MyAnimeList"`). |
| L131–132 (Stat 1) | `Watch Time` / `{{ days }} Days` / `~{{ hours }} Hours Watched` | Inline `style=` on `Days`; capitalization `Hours Watched`. | Label `Watch Time` *(kept for `test_mal_profile.py:247`)* · Value `{{ days }} days` · Sub `~{{ hours }} hours` (`tabular-nums`). |
| L141–143 (Stat 2) | `Episodes Watched` / `Total watched history` | Redundant filler subtext (`Total watched history`). | Label `Episodes` · Value `{{ num_episodes }}` · Sub `{{ num_episodes_rewatched }} rewatched` (omit sub if 0, or `Across all entries`). |
| L152–154 (Stat 3) | `Mean Score` / `Based on anime ratings` | Filler subtext + star SVG next to value. | Label `Mean Score` · Value `★ {{ "%.2f"|format(mean_score) }}` (or `—` if 0) · Sub `Out of 10`. |
| L163–165 (Stat 4) | `Total Collection` / `Titles listed on MAL` | Awkward phrasing (`Total Collection`). | Label `Entries` · Value `{{ total_items }}` · Sub `{{ local_matched_count }} in library` (real product data!) or `Listed on MAL`. |
| L181–183 (Dist header) | `Anime Collection Distribution` / `{{ total_items }} Total Anime` | Verbose title; redundant `Total Anime`. | `Status Breakdown` · `{{ total_items }} {{ 'title' if total_items == 1 else 'titles' }}`. |
| L205 (Section H2) | `Anime Collection` | Generic; redundant with tabs below. | `Anime List` (or omit redundant heading when tabs lead the section, keeping `<h2 class="sr-only">Anime List</h2>` for semantics). |
| L209 (Tab 1) | `Currently Watching` | **Asserted by `test_mal_profile.py:249`**. | Keep `Currently Watching` (contract). |
| L229 (Tab 6) | `All Entries` | Slightly verbose vs `All` on Studio/Schedule. | `All` |
| L238 (Search placeholder) | `Filter anime in this tab...` | Wordy. | `Filter titles...` |
| L248–251 (Sort options) | `Sort: Default`, `Sort: Highest Score`, `Sort: Title A–Z`, `Sort: Most Progress` | Repeating `Sort:` prefix in every option. | `Default`, `Highest Score`, `Title A–Z`, `Most Progress` (matches Studio/Movies). |
| L282 (Missing poster) | `No Poster` (inline `style=`) | Inline style; raw fallback div. | CSS `.mal-poster-fallback` with subtle inline SVG film/image icon (no text clutter, matching v2 poster defensive rules). |
| L293 (Status badge) | `{{ (list_status.status or status_filter)|replace('_', ' ') }}` | Lowercase raw string (`plan to watch`, `on hold`); redundant when user is already inside a specific status tab! | Show status badge **only** on `status == 'all'` tab, normalized to Title Case (`Watching`, `Plan to Watch`, `Completed`, `On-Hold`, `Dropped`). |
| L309 (Card sub) | `Ep 12 / 24 • TV_SPECIAL` | Uses `•` (micro-dot) as separator and raw `|upper` media type (`MOVIE`, `TV_SPECIAL`). | `Ep 12/24 · TV` / `Movie` / `OVA` / `ONA` / `Special` (normalized via backend helper + symmetrical `·` separator). |
| L313 / L316 (Lib badge) | Pill `✓ Library` / Pill `External` | Pill spam on every single card. | Plain accent text `In Library` (`var(--v2-accent-bright)`) only when `in_library` is true — omit `External` badge on cards (matching Studio/Schedule!). |
| L326 / L331 / L340 (Card buttons) | `Play` / `Detail` / `Info` (`title="Explore full info & trailer"`) | Marketing tooltip (`Explore full info & trailer`). | Local: `Play` (`title="Play in AniBase"`) + `Open` (`title="Open in local library"`). External: `+1` (`title="Increment watched episodes"`) + `Info` (`title="View anime details"`). |
| L351–352 (Empty filter) | `No matching anime found` / `Try clearing the title search or switching the library filter.` | Fine, missing Reset action. | `No titles match your filters.` + ghost button `Reset Filters`. |
| L362–368 (Empty tab) | `No anime in this category` / `The category "..." has no titles in your MyAnimeList account yet.` / `View All Collection` | Broken English (`View All Collection`); verbose. | `No titles in {{ status_label }}` / `Nothing is listed under {{ status_label }} on your MyAnimeList account.` / `Show All Entries` (only when `status_filter != 'all'`). |
| L405, L410, L462, L467 (JS errors) | `alert("Failed to refresh profile: ...")`, `alert("Failed to connect to AniBase server.")`, `alert("Failed to update episode: ...")`, `alert("Network error while updating watch status.")` | Blocking native `window.alert()`. | Inline `role="alert"` status bar (`Could not refresh profile from MyAnimeList.`, `Could not update episode count. Check your connection and try again.`). |

---

## 4. Proposed v2 Page Structure & Execution Batches

### 4.1 New Page Layout (Full-Width Flush-Navbar Editorial Surface)

```text
┌─────────────────────────────────────────────────────────────────────────┐
│ #anibaseTopbar (locked global shell — Profile avatar active)            │
├─────────────────────────────────────────────────────────────────────────┤
│ [If unauthenticated]                                                    │
│   MYANIMELIST                                                           │
│   Connect Your MyAnimeList Account                                      │
│   Sign in with MyAnimeList to view watch statistics...                  │
│   [If !client_id_configured: inline warning notice]                     │
│   [ Connect MyAnimeList ]   [ Open Settings ]                           │
├─────────────────────────────────────────────────────────────────────────┤
│ [If authenticated]                                                      │
│ 1. Masthead (borderless, flush left/right)                              │
│    Avatar (72px rounded) | MYANIMELIST [Supporter] [Offline Cache]      │
│                          | <h1>Username</h1>                            │
│                          | Joined YYYY-MM-DD · Location · Updated Xm ago│
│                                     [ Refresh ]   [ View on MAL ↗ ]     │
│                                                                         │
│    [Conditional inline alert/status banner — error / offline / notice]  │
│                                                                         │
│ 2. Full-Width Stat Strip (4 columns, hairline top/bottom, tabular-nums) │
│    WATCH TIME         │ EPISODES           │ MEAN SCORE    │ ENTRIES    │
│    248.2 days         │ 16,000             │ ★ 7.80        │ 342        │
│    ~5,957 hours       │ Across all entries │ Out of 10     │ 46 local   │
│                                                                         │
│ 3. Status Breakdown (compact full-width 6px segmented bar + legend)     │
│    ███████████████████░░░░░░▓▓▓▓▒▒                                      │
│    ● Completed 180   ● Watching 14   ● Plan to Watch 120   ...          │
│                                                                         │
│ 4. Sticky Collection Toolbar (opaque --v2-canvas top mask)              │
│    [Currently Watching 14] [Plan to Watch 120] [Completed 180] ...      │
│                         14 titles  [ 🔍 | All ▾ | Default ▾ | ⊞ ≡ ]    │
│                                                                         │
│ 5. Collection Stage (Grid 2:3 borderless OR Tabular List)               │
│    - Grid: 2:3 poster (slim bottom progress bar) + title + Ep/Fmt/★     │
│            + In Library (accent) + subtle action links                  │
│    - List: thumb + title (flex) | Format | Ep 12/24 | ★ 8 | In Lib | ↗  │
│    - Empty filter state (+ Reset Filters ghost button)                  │
│    - Truncation footer note (if >100 items in tab)                      │
└─────────────────────────────────────────────────────────────────────────┘
```

### 4.2 Execution Batches (Ordered by Impact; Backend Isolated)

| Batch | Goal & Scope | Files Touched | Touches Backend / Contracts? | Risk |
| --- | --- | --- | --- | --- |
| **Batch A — Backend Data & Sync Reliability** *(isolated backend batch)* | 1. Add media-type & MAL status normalization helper (`tv_special` → `TV Special`, `movie` → `Movie`, `ona` → `ONA`, etc.).<br>2. Pass `cached_at_label` (or relative timestamp), `local_matched_count`, `list_error`, and `list_has_more` (`paging.next`) to `mal_profile.html`.<br>3. In `mal_refresh_profile()`, return `is_stale` and `ok: False` if forced refresh fails to reach MAL.<br>4. In `mal_update_progress()`, invalidate cached `mal_animelist_*` and `mal_profile_cache` after a successful update so reload shows fresh progress. | `anibase/integrations/mal.py`, `anibase/web/routes_pages.py`, `anibase/web/api/tracking_routes.py` | **Yes (Backend only)** — additive context vars; existing JSON keys (`ok`, `user`, `result`) preserved. | Low–Medium |
| **Batch B — Extract JS to `static/js/mal-profile.js`** | Move all 170 lines of inline `<script>` from `templates/mal_profile.html` into `static/js/mal-profile.js`:<br>- Read API URLs from `data-refresh-url` / `data-update-url`.<br>- Replace `window.alert()` with non-blocking inline feedback banner (`role="alert"` / `role="status"`).<br>- Add **Grid / List** view switcher (persisted in `localStorage`) and **Reset Filters** button handler.<br>- Add broken-poster `onerror` fallback handler & optimistic `+1` rollback.<br>- Register `'static/js/mal-profile.js'` in `scripts/build_arch_linux.py` `REQUIRED_ASSETS`. | `static/js/mal-profile.js` (new), `templates/mal_profile.html` (script tag + `data-*` only), `scripts/build_arch_linux.py` | **No** (all existing IDs, `data-*`, endpoints intact). | Low |
| **Batch C — Rebuild `templates/mal_profile.html` (v2 Markup & Copy)** | Rewrite template markup cleanly to the v2 layout above:<br>- Remove `.mal-page-glow`, blurred avatar ambient banner, 4 KPI icon boxes, and all inline `style="..."` attributes.<br>- Implement Guest state (handling both `client_id_configured == True` and `False`), Masthead, 4-metric Stat Strip, Status Breakdown bar, Sticky Toolbar + unified control pill, Grid & Tabular List markup, inline feedback banner, empty states, and truncation note.<br>- Apply all copy cleanups from §3 (keeping test-asserted `"Watch Time"`, `"Currently Watching"`, `"Connect Your MyAnimeList Account"`). | `templates/mal_profile.html` | **No** (preserves all route URLs, IDs, `data-*`, and test-asserted strings). | Medium |
| **Batch D — Rewrite `static/css/mal-profile.css` from Scratch (v2)** | Delete all 1,449 lines of `static/css/mal-profile.css` and write a clean ~450–550 line v2 stylesheet:<br>- 100% `--v2-*` & `--v2-modal-*` tokens (0 legacy tokens, 0 hardcoded accent/surface hex, semantic status colors distinguishable from Crimson Rose).<br>- Flush-navbar `padding-inline: clamp(24px, 4.5vw, 64px)` outer shell.<br>- Sticky toolbar with opaque `var(--v2-canvas)` top mask.<br>- Defensive CSS: `aspect-ratio: 2/3`, `contain: layout paint`, `font-size: 0; color: transparent` on `<img>`, `min-width: 0` ellipsis, `tabular-nums`, `:focus-visible` rings, `prefers-reduced-motion`.<br>- Responsive rules for `<= 1024px`, `<= 768px`, `<= 520px`.<br>- Bump `?v=4` on `mal-profile.css` and `?v=1` on `mal-profile.js`. | `static/css/mal-profile.css`, `templates/mal_profile.html` (cache-busters) | **No** | Low |
| **Batch E — Verification & Tests** | Add/update unit tests and run full static + automated verification:<br>- Add `templates/mal_profile.html` to `test_key_pages_have_h1_headings` in `tests/test_seo_meta.py`.<br>- Add tests in `tests/test_mal_profile.py` for: unconfigured Client ID notice, stale/offline notice rendering, normalized `media_type` (`MOVIE` → `Movie`), cache invalidation after `mal_update_progress`, and `mal_refresh_profile` stale failure response.<br>- Run `node --check static/js/mal-profile.js`, CSS brace + illegal-token check, and `tests.test_mal_profile`, `tests.test_seo_meta`, `tests.test_build`. | `tests/test_mal_profile.py`, `tests/test_seo_meta.py` | **Tests only** | Low |

---

## 5. Tokens, 4-Theme Parity, Responsive & Test Checklist

### 5.1 Token & 4-Theme Rules (`static/css/core.css`)

- **Allowed tokens:** `--v2-canvas`, `--v2-surface`, `--v2-glass-bg`, `--v2-glass-bg-strong`, `--v2-glass-border`, `--v2-accent`, `--v2-accent-bright`, `--v2-accent-soft`, `--v2-accent-border`, `--v2-ink`, `--v2-ink-dark`, `--v2-muted`, `--v2-modal-*`, `--font-sans`, `--font-jp`.
- **Hairlines:** `color-mix(in srgb, var(--v2-glass-border) 60%, transparent)` (never invent `--v2-border-subtle`).
- **Banned tokens:** `--bg`, `--bg2`, `--card`, `--border`, `--text`, `--text-secondary`, `--primary`, `--primary-hover`, `--cyan`, `--surface-glass`.
- **Distribution bar & semantic status colors (4-theme safe, including Crimson Rose `#e11d48`):**
  - `Watching`: `var(--v2-accent)` (follows active theme)
  - `Completed`: `#10b981` (or `color-mix(in srgb, #34d399 82%, var(--v2-surface))` — distinct from Blue/Orange/Rose; paired with text label in legend)
  - `Plan to Watch`: `color-mix(in srgb, var(--v2-ink) 34%, transparent)` (neutral editorial)
  - `On-Hold`: `#f59e0b` (amber, paired with label)
  - `Dropped`: `color-mix(in srgb, var(--v2-muted) 45%, transparent)` (muted slate, avoids clashing with Crimson Rose accent)
  - Error banners: `#f97316` (orange semantic error + warning SVG icon, clearly distinguishable from Crimson Rose `#e11d48`).
- **Glass discipline:** Zero nested `backdrop-filter`; sticky toolbar uses solid `var(--v2-canvas)` mask rather than blur.

### 5.2 Responsive Breakpoints

- **Desktop (`>= 1025px`):** 4-column stat strip; single-row sticky toolbar (tabs left, control pill right); auto-fill 2:3 grid (`minmax(168px, 1fr)`) or full-width tabular list.
- **Tablet (`769px – 1024px`):** 2×2 stat strip; toolbar wraps cleanly into 2 rows (scrollable tabs row + right-aligned control pill); grid `minmax(150px, 1fr)`.
- **Mobile (`<= 768px`):** Compact masthead (avatar 56px, actions full-width or stacked below); 2×2 stat strip; horizontally scrollable tabs; full-width search + sort controls; 2-column poster grid (`minmax(140px, 1fr)`) or compact stacked list rows (format & secondary columns tucked below title).

### 5.3 Verification Commands

- `node --check static/js/mal-profile.js`
- CSS `{`/`}` balance + zero legacy/invented tokens check on `static/css/mal-profile.css`
- Zero inline `<script>`, zero `style="..."`, zero `onclick=` in `templates/mal_profile.html`
- `.venv/bin/python -m unittest tests.test_mal_profile tests.test_seo_meta tests.test_build -v`
- Visual confirmation by user across **Dark Blue**, **Dark Green**, **Dark Orange**, and **Crimson Rose** before moving MAL Profile to Locked in `AGENTS.md`.

---

## 6. Intentionally NOT Changed (and Why)

1. **OAuth2 PKCE flow (`/api/mal/login`, `/api/mal/callback`, `/api/mal/disconnect`)** — security-critical auth flow already tested and managed in Settings; no functional changes needed.
2. **Global topbar profile link & avatar (`templates/base.html`, `templates/anime.html`)** — Locked v2 global shell; already highlights active `/profile` and `/mal/profile` routes properly.
3. **MAL scrobble toast (`core.css` `.mal-scrobble-*`) & Settings MAL card (`settings.css`)** — Locked v2 surfaces; out of scope and completely independent from `mal-profile.css`.
4. **Full multi-page server pagination / infinite scroll of 1,000+ MAL entries** — `get_mal_user_animelist()` currently fetches the 100 most recently updated entries per status tab to stay fast and avoid MAL API rate limits; instead of adding heavy pagination complexity in this redesign, we surface an honest truncation note when `paging.next` is present.
5. **Inline score editing / status dropdown / review composer on MAL Profile cards** — rating & review already live in the Player/Detail post-watch flow (`api_mal_rate_review`); keeping MAL Profile focused on overview, quick `+1` episode increment, and jumping into local `Play` / `Detail` / `Info` avoids duplicating full MAL list management UI.
6. **External Anime page (`/anime/external/mal/<mal_id>`)** — separate v1 surface with its own template (`external_anime.html`) and stylesheet (`external-anime.css`); will be audited and planned separately.

---

## 7. Post-Browser Audit & Revision Plan (Rev 1 — `planned`)

Audited from live browser screenshot (1920px desktop, 4-theme verification) and code inspection.

### 7.1 Functional & Visual Findings

| # | Severity | Issue Observed | Root Cause | Fix |
| --- | --- | --- | --- | --- |
| **F1** | **Critical (Bug)** | Search input & `All / In Library / External` filter update `#malVisibleCount` accurately, **but poster cards never hide**. | CSS specificity bug in `static/css/mal-profile.css`: `.mal-card[hidden] { display: none; }` `(0,2,0)` appears *before* `.mal-anime-grid[data-view-mode="grid"] .mal-card { display: flex; }` `(0,3,0)` and `[data-view-mode="list"] .mal-card { display: grid; }` `(0,3,0)`, so `display: flex/grid` overrides `[hidden]`. | Place `.mal-anime-grid .mal-card[hidden] { display: none !important; }` after both Grid and List rules. |
| **F2** | **Critical (Visual Bug)** | Under `STATUS BREAKDOWN`, the **segmented bar (`.mal-dist-bar`) and legend (`.mal-dist-legend`) are completely invisible** — replaced by an empty black gap. | `.mal-sticky-toolbar` (`z-index: 30`) has `::before { top: -80px; height: 80px; background: var(--v2-canvas); }`, which paints an 80px solid black rectangle directly over `.mal-dist-bar` and `.mal-dist-legend` above it even at `scrollY = 0`. | Adopt the exact `studio-redesign.css` veil pattern: `body.mal-profile-page-body::before` (`position: fixed; top: 0; left: 0; right: 0; height: 74px; background: var(--v2-canvas); z-index: 25; pointer-events: none;`) to seal the gap under `#anibaseTopbar`, and restrict `.mal-sticky-toolbar::before` to `top: 0; bottom: 0;`. |
| **F3** | **High (Visual Density)** | On 1920px desktop, `minmax(172px, 1fr)` crowds **9 narrow posters per row**, causing card footers (`In Library`, `Play`, `Open`) to collide and repeat noisily across every card. | Grid minimum width is too small (`172px`), and `Open` / `Info` buttons duplicate clicking the poster or title link. | Raise grid track to `minmax(196px, 1fr)` (`gap: 32px 22px`, ~7–8 comfortable columns on 1920px). Remove redundant `Open` and `Info` buttons (poster + title already link to local/external detail). Keep only `In Library` + `Play` (local) or `+1` (external on `watching` tab). |
| **F4** | **Medium (Toolbar Ergonomics)** | `.mal-control-pill` has an always-open search field + 3 chips + sort + view toggle, making the toolbar tight at 1366–1440px. | Search input permanently consumes ~160px even when unused. | Match `Studio` & `Movies` expandable search button pattern: compact magnifying-glass icon inside `.mal-control-pill` that smoothly expands on click/focus (collapses when empty on blur), plus crisp custom SVG chevron on `#malSortSelect`. |
| **F5** | **Medium (Data Honesty)** | Stat 4 (`ENTRIES: 1,088`) shows `9 in library` underneath, which is actually the matched count for the current `Watching` tab (9 of 10), not out of 1,088 total MAL entries. | `local_matched_count` counts matches only in the currently fetched `animelist` tab, while Stat 4 displays account-wide `total_items`. | Clarify subtext accurately: show `Listed on MAL` under account-wide `ENTRIES` (and keep `In Library` count on the `In Library` filter chip or tab summary, e.g. `In Library 9`), so numbers never contradict each other. |
| **F6** | **Low (Copy & Typography)** | `Asia/Ujung_Pandang` displays a raw underscore; `★ 7.01` in `MEAN SCORE` is plain white instead of subtle accent star. | Raw `user.time_zone` rendered without underscore normalization; `.mal-stat-value` has no accent span on `★`. | Render `{{ user.time_zone|replace('_', ' ') }}` in masthead; wrap the `★` in `Mean Score` with `<span class="mal-stat-star">★</span>` tinted `var(--v2-accent-bright)`. |
| **F7** | **Low (List Mode Consistency)** | Mode `List` lacks right-aligned fixed-width columns (`Format`, `Progress`, `Score`, `Library`, `Action`) and smooth alignment matching `Studio` List view. | List view currently reuses Grid's inline metadata row without column tracks. | Upgrade `[data-view-mode="list"]` to align metadata into crisp right-aligned fixed `tabular-nums` tracks flush with the toolbar right edge. |

### 7.2 Revision 1 Batches (Awaiting Approval)

| Batch | Scope | Files Touched | Touches Backend? | Risk |
| --- | --- | --- | --- | --- |
| **Rev R1 — Fix Critical Bugs (F1 + F2)** | Fix `.mal-anime-grid .mal-card[hidden] { display: none !important; }` so search & library filters work in both Grid and List modes; replace `.mal-sticky-toolbar::before` negative-top mask with fixed `body.mal-profile-page-body::before` veil so `STATUS BREAKDOWN` bar & legend render cleanly without overlap. | `static/css/mal-profile.css`, `templates/mal_profile.html` (cache-buster) | No | Very Low |
| **Rev R2 — Card Grid, Data Honesty & Copy Polish (F3 + F5 + F6)** | Widen grid cards (`minmax(196px, 1fr)`), remove redundant `Open` & `Info` card buttons, fix `ENTRIES` subtext (`Listed on MAL`) + show live matched count on `In Library` filter chip (`In Library 9`), normalize `time_zone` underscore, and accent `★` in `Mean Score`. | `templates/mal_profile.html`, `static/css/mal-profile.css` | No | Low |
| **Rev R3 — Expandable Search Pill & Tabular List Polish (F4 + F7)** | Convert search input inside `.mal-control-pill` into click-to-expand search matching Studio/Movies; style custom SVG chevron on `#malSortSelect`; align List mode into clean fixed-width `tabular-nums` columns flush with the toolbar right edge; bump cache-busters & re-run `node --check` + `tests.test_mal_profile` + `tests.test_seo_meta`. | `templates/mal_profile.html`, `static/css/mal-profile.css`, `static/js/mal-profile.js` | No | Low |
| **Rev R4 — Footer Colophon & CSS `line-clamp`** | Add editorial `<footer class="mal-colophon">` (`AniBase · MyAnimeList` + `#malBackToTop` button honoring `prefers-reduced-motion`) matching `Movies`, and add standard `line-clamp` alongside `-webkit-line-clamp` in `mal-profile.css`. | `templates/mal_profile.html`, `static/css/mal-profile.css`, `static/js/mal-profile.js` | No | Very Low |
| **Rev R5 — Season-Aware Library Matching & External `Anime Info`** | Index season subfolders inside anime folders by per-season `mal_id` and `anilist_id`, normalize season/part/cour title fallbacks (`2nd Season`/`II` vs `Season 2`, `Part 2`/`Cour 2`) with strict `(season_num, part_num)` parity so seasons never cross-match, restore the `Anime Info` button on external cards, and add unit tests covering multi-season franchises. | `anibase/integrations/mal.py`, `anibase/metadata.py`, `templates/mal_profile.html`, `tests/test_mal_profile.py` | Yes (Backend matching + template) | Low |
| **Rev R6 — Studio Parity (Grid/List Sizing, Scatter Reveal & List Cursor Preview)** | Match Studio's Grid (`minmax(172px, 1fr)`, `gap: 28px 18px`; mobile `minmax(136px, 1fr)`) and List (`44×60` thumb, `padding: 9px 12px`, `var(--v2-glass-bg)` hover) sizing, add WAAPI + `IntersectionObserver` scatter reveal for both Grid and List (`prefers-reduced-motion` honored), and add the floating kinetic cursor preview card (`#malListPreview`) on desktop List mode hover. | `templates/mal_profile.html`, `static/css/mal-profile.css`, `static/js/mal-profile.js` | No | Low |
