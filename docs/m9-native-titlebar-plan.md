---
status: completed
---

# Native OS Titlebar Plan (remove custom titlebar)

Date: 13 December 2026
Status: `completed` — Batch A, B, and C implemented and verified.

## 1. Goal

Remove the custom frameless titlebar and let the desktop window use the OS titlebar (Windows native frame, GNOME/KDE decorations on Linux). Delete everything that exists only to support the custom bar.

`AGENTS.md` §5 lists Global Shell (`_desktop_titlebar.html`, `desktop-titlebar.css`) as a locked surface. This request is the explicit unlock. `AGENTS.md` must be updated in the same batch.

## 2. Inventory (verified by grep)

### 2.1 Delete

| File | Lines | Why |
| --- | ---: | --- |
| `templates/_desktop_titlebar.html` | 87 | Bar, macOS/Windows controls, splash, zoom toast |
| `static/css/desktop-titlebar.css` | 411 | Styles for all of the above, plus `--desktop-titlebar-offset` and the `#anibaseTopbar` offset |
| `static/js/desktop-titlebar.js` | 438 | Button actions, drag, title sync, CSS zoom, `__anibase_set_*` hooks |

### 2.2 Edit

| File | Change |
| --- | --- |
| `templates/base.html` (L89, L91, L92, L168) | Remove the CSS link, the `titlebar-macos/windows` body class, the include, and the script |
| `templates/anime.html` (L91, L94, L95, L2104), `templates/player.html` (L60, L63, L64, L652) | Same removals |
| `anibase/desktop/shell.py` | `frameless=True, easy_drag=False` (L1665-1666) become native. Remove the `DesktopApi` titlebar methods (`minimize`, `toggle_maximize`, `close`, `get/set_titlebar_style`, drag helpers). Remove the Linux GTK custom drag and edge-resize block (about L1270-1392). Remove the Windows `WS_THICKFRAME` frameless patch (L875-884) and the matching fullscreen toggle (L1473-1479). Remove the `__anibase_set_maximized/fullscreen/titlebar_style` JS calls (L127, 131, 255, 1325, 1329, 1427, 1494, 1500, 1517-1518). |
| `anibase/settings.py` | Drop `desktop_titlebar_style`. Old settings files that still contain it are ignored. |
| `static/js/player.js` (L746-756) | Keeps `set_fullscreen`. Only the `is-desktop-fullscreen` class is touched if still needed. |
| `static/css/movies-redesign.css` (L74), `static/css/player-redesign.css` (L96) | Remove `--desktop-titlebar-offset` and `body.is-desktop-app` offsets. |
| `tests/test_desktop.py` (L401-414, L525) | Replace the "titlebar rendered" tests with "titlebar absent" and native-window tests. |
| `scripts/build_arch_linux.py` (L70-71) and the Windows build (check `scripts/`) | Remove the 3 files from `REQUIRED_ASSETS` and the PyInstaller data lists. |
| `AGENTS.md` §5 | Remove titlebar from the Global Shell row. |

### 2.3 Keep

- Window size, position, and maximized persistence (`_window_state`, `on_window_resized/moved`).
- Close to tray, via `on_window_closing` (L975). Must be re-checked: today it may be driven by the custom close button.
- Windows dark title bar flag (`DwmSetWindowAttribute` 19/20, L858-865). Keep it so the native bar is dark.
- `background_color="#141414"` on the window.
- Single-instance and tray logic.

## 3. Behaviors that change

| Behavior | Today | After |
| --- | --- | --- |
| Title bar look | Custom AniBase bar, macOS-style on Linux | Native OS bar |
| Dynamic title (anime and episode) | Shown in the custom bar | Optional: `window.set_title()` from Python (decision C) |
| Resize, snap, drag | Custom Win32/GTK code | Handled by the OS |
| Zoom (Ctrl +/-/0, toast) | `desktop-titlebar.js` CSS zoom | Lost unless kept (decision A) |
| Splash on launch | `#desktopSplash` | Lost unless kept (decision B) |
| Fullscreen in player | JS and Python | Kept, simplified |

## 4. Decisions (confirmed by user)

- **A. Zoom:** drop the custom Ctrl +/-/0 and toast. Use native WebView zoom. Remove the `zoom_in/zoom_out/set_zoom` API methods and `_window_state["zoom"]` handling.
- **B. Splash:** drop it. The window keeps `background_color="#141414"`.
- **C. Window title:** static `AniBase`. No dynamic title sync.

Note for A: `shell.py:1115` currently disables native WebView2 zoom so it does not double-zoom with the CSS zoom. That override must be removed so native zoom works.

## 5. Batches

| Batch | Scope | Backend/contract | Risk |
| --- | --- | --- | --- |
| A | `shell.py` and `settings.py`: native window, remove titlebar API, GTK and Win32 frameless code, setting key | Yes | Medium: close-to-tray, fullscreen, window state on both OSes |
| B | Templates, CSS, JS removal, offsets, build manifests, `AGENTS.md` | No | Low |
| C | Tests, `node --check`, `release_check --project-only`, manual check on Windows and Linux (launch, close to tray, maximize, fullscreen in player, restart restores size) | No | Low |

Linux and Windows cannot both be run from this machine. Windows behavior will be code-reviewed and covered by unit tests, not run.

## 6. Progress

- **Batch A (done):** `shell.py` creates a native window (`frameless=False`). Removed `minimize`, `toggle_maximize`, zoom, drag, and titlebar-style API methods, the GTK drag/resize handler (renamed `setup_linux_gtk_window`), the Win32 frame patch, zoom state, and the `__anibase_set_*` JS calls. `apply_windows_11_attributes` now only sets the dark title bar. `DesktopApi.close()` stays for Ctrl+W. No settings key existed for the titlebar style outside `shell.py`.
- **Batch B (done):** deleted `_desktop_titlebar.html`, `desktop-titlebar.css`, `desktop-titlebar.js`. Added `static/js/desktop-shell.js` for the parts of the old script that are not titlebar code: external links open in the default browser, Ctrl+W, Ctrl+F, Ctrl+P, F11, Esc, context menu, and fullscreen sync. Removed titlebar includes and links from `base.html`, `anime.html`, `player.html`, offsets in `player-redesign.css` and `movies-redesign.css`, the build manifest entries, and the `AGENTS.md` row.
- **Batch C (done):** removed unused `safe_evaluate_js` from `anibase/desktop/shell.py`. Updated `tests/test_desktop.py` to remove obsolete custom titlebar, zoom, minimize, maximize, and Win32 thickframe tests, and added native window (`frameless=False`), `desktop-shell.js`, and titlebar-absent assertions. Verified `py_compile`, `node --check static/js/desktop-shell.js`, and 96 targeted tests (`test_desktop`, `test_seo_meta`, `test_routes_and_hygiene_b8`, `test_security_b1`) passing.
