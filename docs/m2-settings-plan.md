---
status: completed
---

# Settings v2 polish plan

Date: 12 December 2026
Status: `implemented` — verified (show-all + scrollspy, dead CSS pruned)
Surface: Settings (`/settings`) — `templates/settings.html`, `static/css/settings.css`, `static/js/settings.js`
Backend: `anibase/web/routes_pages.py` (`settings_page()`), `anibase/web/api/settings_routes.py`, `anibase/web/api/backup_routes.py`, `anibase/web/api/path_routes.py`, `anibase/player.py`

## Scope

Polish only the Settings template, its CSS and JavaScript for the requested batches. Keep the existing page structure and behavior; do not edit Movies, backend routes, API contracts, or form IDs/names.

## Batch A — Header

- Add an uppercase Settings eyebrow with a section count derived from rendered `.settings-card` sections.
- Add a responsive stat strip matching the Movies archive strip.
- Derive library folder, movie file, storage, and theme values from existing page elements and update them when those elements change.

## Batch B — Theme cards

- Add an accent swatch and compact theme preview to each preset.
- Resolve each preview color from the matching theme's existing `--v2-*` tokens.
- Style the selected theme label as a small accent pill; preserve radio behavior, live preview, and Save Settings.

## Batch C — Sidebar

- Replace the solid active fill with a restrained accent rail and neutral row treatment.
- Add small inline SVG icons to existing category links.
- Preserve category targets, filtering, scroll-spy, and responsive sidebar behavior.

## Batch D — Action hierarchy

- Keep Browse and Auto-Detect visually quiet, emphasize Check Paths within the Library group, and keep Add Path secondary.
- Keep Remove neutral until hover or keyboard focus; preserve existing interaction behavior.
- Apply the same hierarchy to Movie Path, External Player, Screenshot Folder, and other matching path controls.

## Batch E — Section rhythm

- Add concise uppercase section labels, align heading/description typography with the Movies archive rhythm, and increase section whitespace without adding dividers.
- Thicken the storage bar and place its existing free/total/used text beside it.

## Batch F — Path rows

- Align path icons, editable fields, existing validation badges/counts, and Browse/Remove actions into compact rows.
- Keep long paths accessible through full-value titles and prevent narrow-screen overflow.
- Reuse existing validation behavior and verify a deliberately invalid path.

## Batch G — Final polish

- Extend the header stat strip across the full content width with the Movies-style top and bottom rules.
- Generate numbered section eyebrows from section order and their existing sidebar group labels.
- Align all path rows to shared icon, input, status, and action columns; keep long external-player feedback readable.
- Use the active accent token for the thicker storage fill and align Remove controls with Browse.

## Batch H1 — Shortcut rebinding affordance

- Make each shortcut row clickable and keyboard-focusable; Enter or Space on the row starts recording.
- Add a restrained edit cue on hover/focus while leaving the keycap button's native activation intact.
- Confirmed existing behavior: Escape cancels recording, restores the previous key display, and does not change the stored input; keep this behavior and show the cancellation hint.
- Do not alter combo parsing, duplicate validation, or form persistence.

## Batch H2 — Shortcut layout

- Use two shortcut columns at 1200px and wider, with one column below; keep each row's label, description, keycap, and reset control together.
- Reduce nested keycap pills, disable default-valued per-row resets, and mark modified rows subtly.
- Align separators/highlights to the section edge and render subgroup labels as uppercase eyebrows with live item counts.
- Keep the displayed key in sync after a recorded change; Escape still restores the prior value.
- Preserve filtering, conflict feedback, action ids, form names, and storage behavior.

## Batch H3 — Shortcut finish

- Set keycap buttons to a consistent 32–34px height and shared minimum width; keep each combo inside one control.
- Add horizontal breathing room to row hover/recording highlights while keeping row separators aligned with the section heading.
- Tighten label-to-keycap spacing without changing the two-column breakpoint or row order.
- Keep the recording hint only if it fits beside labels at 1200px, 1280px, and 1440px; otherwise shorten it or move the Esc hint.
- Replace action descriptions with concise, consistent English copy. Keep the exact copy list below; do not change shortcut behavior or persistence.

## Batch H5 — Shortcut alignment polish

- Enlarge only `-`, `+`, `?`, and arrow glyphs inside keycaps; keep the outer keycap dimensions and row height unchanged.
- Align shortcut labels with subgroup headings and eyebrows by offsetting the row highlight outward while retaining its inner padding.
- Keep row separators on the content edge, independent of the expanded hover and recording highlights.
- Apply the symbol style to both initial values and keycaps refreshed after recording; do not change recording, conflict, reset, or storage behavior.

## Batch I — Integrations & Network

### I1 — Discord

- Use “Integrations & Network” consistently for the section and sidebar; make the Discord group label a compact eyebrow.
- The test endpoint already returns `connected`, `discord_not_running`, `invalid_id`, `missing_id`, `missing_dependency`, or `error`; retain that endpoint and contract.
- Map outcomes to clear status badges, keeping the detail message visible. Show `Not tested` before a test and `Testing...` while it runs.
- User-provided default Discord Client ID: `1551254908127281202`. Show it as the empty-field placeholder, use it when the saved field is blank, and let “Use default” clear a custom value.
- Disable and dim the Client ID controls when Discord RPC is off.

### I2 — LAN

- Use a two-column helper card with status and a labeled address/copy control on the left, QR and short instruction on the right.
- Hide the address/QR card while LAN access is off; show an explicit off state and the same-network privacy note while enabled.
- `main.py` chooses the bind host at startup from the saved LAN setting, so access changes require saving and restarting AniBase.

### I3 — Integrations & Network finish

- Match the LAN group eyebrow and label/input grid to Discord; keep the address chip on the same form column.
- Use concise, non-repeating Discord test details, hide the Desktop prerequisite only after a successful connection, and restore the Client ID default hint.
- Keep LAN notes visually aligned; show restart guidance only while the current toggle differs from its page-load value.
- Preserve existing IDs, form names, endpoint behavior, and stored settings.

### H3 description copy

- Play / Pause — “Toggle playback.”
- Fullscreen — “Toggle fullscreen.”
- Mute / Unmute — “Toggle audio mute.”
- Toggle Subtitles — “Toggle soft subtitles.”
- Seek Backward (5s) — “Seek back 5 seconds.”
- Seek Forward (5s) — “Seek forward 5 seconds.”
- Seek Backward (30s) — “Seek back 30 seconds.”
- Seek Forward (30s) — “Seek forward 30 seconds.”
- Previous Episode — “Go to the previous episode.”
- Next Episode — “Go to the next episode.”
- Episode Playlist — “Show or hide the episode queue.”
- Volume Up (+5%) — “Raise volume by 5%.”
- Volume Down (-5%) — “Lower volume by 5%.”
- Speed Up (+0.25x) — “Increase playback speed by 0.25×.”
- Speed Down (-0.25x) — “Decrease playback speed by 0.25×.”
- Picture-in-Picture — “Open Picture-in-Picture.”
- Mini Floating Player — “Show or hide the mini player.”
- Skip Intro / Outro — “Skip a detected opening or ending.”
- Capture Screenshot — “Save a screenshot to the configured folder.”
- Shortcuts Overlay — “Open the keyboard shortcuts overlay.”

## Verification

- Batches A–G passed JavaScript syntax, CSS brace balance, `git diff --check`, and 36 Settings path/shortcut tests; their browser checks passed on four themes and narrow widths.
- Batch H Escape behavior was checked in the existing recorder code before implementation.
- H1 browser checks passed for row click, Enter, Space, Escape cancellation, and the hover edit cue.
- H2 passed all 6 `tests.test_shortcuts` tests, JavaScript syntax, CSS brace balance, and `git diff --check`.
- Browser verified conflict, modified/reset, empty-filter, and recording states; key display stays synchronized after a recorded change and Escape restores the prior value.
- The two-column list appears at 1200px and collapses below it; 390px and 320px layouts fit without document overflow. All four active theme accent tokens were verified.
- H3 keycaps measured 34px high with a 44px shared minimum width; row highlights have 8px side padding and dividers remain full-width.
- At 1200px, 1280px, and 1440px, the full recording hint fits with a 12px label gap and no overlap. At 320px and 390px, the hint shortens to “Press keys... · Esc”; all rows remain within the viewport.
- Four themes retained accent-token parity; the conflict, modified/reset, empty-filter, and Special Features final-row states were rechecked. The last row is reachable at 320px, 390px, and 1440px.
- H1, H2, and H3 are committed and pushed separately to `v2-redesign`.
- H5 passed six shortcut tests, JS syntax, CSS brace balance, and `git diff --check`.
- At 320px, 390px, 1200px, 1280px, and 1440px, no document overflow was present; labels and dividers aligned with subgroup headings. Keycaps remained 34px high while symbol glyphs rendered at 15px.
- Blue, Green, Orange, and Crimson Rose used their active accent tokens; hover and recording highlights were checked in each theme, and Escape still cancels recording.
- The initial template and live keycap renderer apply the same symbol-only class; only display markup changed in JavaScript.
- Discord test outcome states listed above were verified from `api_settings_test_discord`; no route or response contract changes are planned.
- LAN binding is selected once at server startup from `lan_access_enabled`; I2 will state that saving and restarting are required.
- I1 passed 54 Settings/Discord tests (the opt-in browser-only unit test remains skipped), JS syntax, CSS brace balance, and `git diff --check`.
- I1 browser checks covered 320px, 390px, 1280px, and 1440px with all four themes; no overflow. The default ID is sent when the field is empty, custom values expose “Use default”, test outcomes map to status badges, and RPC-off controls dim/disable while the stored ID remains in the submitted form.
- `Testing...` was observed while the test request was pending; the resulting `Connected` state updated the live status region.
- I2 passed 54 Settings/Discord tests (the opt-in browser-only unit test remains skipped), JavaScript syntax, CSS brace balance, and `git diff --check`.
- I2 browser checks covered 390px, 767px, and 1280px in Dark Blue, Dark Green, Dark Orange, and Crimson Rose; no document overflow. The LAN grid stacks at narrow widths and uses two columns on desktop.
- The off notice and hidden card, enabled card, restart instructions, same-network note, QR instruction, and `Copied` live feedback were verified. Toggle checks were browser-only and did not save settings.
- I2 changed only the Settings template, CSS, JavaScript, and this plan; no backend, endpoint, or persisted form contract changed.
- I3 passed 54 Settings/Discord tests (the opt-in browser-only unit test remains skipped), JavaScript syntax, CSS brace balance, and `git diff --check`.
- I3 browser checks covered 320px, 390px, 767px, 1024px, 1280px, and 1440px in all four themes; no overflow, with the LAN address chip aligned to the Client ID input within 2px.
- Mocked browser responses verified Discord Connected, Invalid ID, Discord not running, and Testing states; blank Client ID sent the existing default. The Desktop note hides only when Connected, and RPC off disables the input and test button.
- LAN toggle checks confirmed off/on card visibility and restart guidance appearing only while settings differ from page-load state; settings were not saved. Desktop and mobile section layouts were visually checked.
- I3 changed only Settings presentation and this plan; no backend, endpoint, settings IDs/names, or stored format changed.

## Explicitly skipped

- No validation logic was added for Screenshot Folder or Download Folder; those rows show a neutral "Not checked" badge because they have no existing validator.
- No Remove confirmation was added because the existing path-removal behavior did not have one.
- No changes to Movies, the global shell, or endpoint paths/contracts. I1 only applies the default Discord ID through existing settings resolution and health state.
- No extra Settings batch or unrelated section was changed; no new browser-test framework was added because the shortcut UI states were exercised directly in the integrated browser.
