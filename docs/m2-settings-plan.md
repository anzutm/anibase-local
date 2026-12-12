---
status: in progress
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

- Check CSS syntax and JavaScript syntax, targeted Settings tests, and `git diff --check`.
- Verify all four themes, existing path validation and Check Paths, invalid-path feedback, responsive path rows, and narrow-screen layout in the browser.
- Keep each batch in its own commit and push only to `v2-redesign`.

## Explicitly skipped

- No changes to Movies, the global shell, page layout structure, backend, endpoints, or form contracts.
