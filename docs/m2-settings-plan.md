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

## Verification

- Passed JavaScript syntax, CSS brace balance, `git diff --check`, and 36 Settings path/shortcut tests.
- Browser verified all four theme tokens, existing Check Paths results, a deliberately missing Movie Path, and zero path-row overflow at 390px and 320px.
- Each batch has its own commit and was pushed to `v2-redesign`.

## Explicitly skipped

- No validation logic was added for Screenshot Folder or Download Folder; those rows show a neutral "Not checked" badge because they have no existing validator.
- No Remove confirmation was added because the existing path-removal behavior did not have one.
- No changes to Movies, the global shell, page layout structure, backend, endpoints, or form contracts.
