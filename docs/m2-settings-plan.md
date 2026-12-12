---
status: completed
---

# Settings v2 polish plan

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

## Verification

- Batches A–G passed JavaScript syntax, CSS brace balance, `git diff --check`, and 36 Settings path/shortcut tests.
- Browser verified the full-width stat strip, dynamically numbered/grouped section labels, aligned path columns, readable external-player status, and 44px Browse/Remove controls.
- The storage fill matched the active accent token in all four themes; path rows had no overflow at 1024px, 390px, or 320px.
- Batch G is included in one commit and pushed to `v2-redesign`.

## Explicitly skipped

- No validation logic was added for Screenshot Folder or Download Folder; those rows show a neutral "Not checked" badge because they have no existing validator.
- No Remove confirmation was added because the existing path-removal behavior did not have one.
- No changes to Movies, the global shell, page layout structure, backend, endpoints, or form contracts.
