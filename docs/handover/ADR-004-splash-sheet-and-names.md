# ADR-004: Splash sheet, revision in the file name, removing sheets

Date: 25 November 2026. Status: accepted (owner, after a grilling session and rendered mockups in `docs/ui-preview/transmittal-*.png`).

## Why
A transmittal should carry only the cover ("splash") sheet, and its file name should be the project's ISO 19650 name
plus the revision being issued, so each issue is named the way the office already names it.

## Decisions
1. **Name** = Project Information parameter **`Project File Name`** (set in `config/naming.json` as `file_name_param`)
   + `-` + the splash sheet's **Current Revision** (the number shown in its title block, e.g. `P03`).
   Example: `24017-ABC-XX-ZZ-M3-A-0001-P03`. The date is no longer in the name. Hyphens inside the parameter are kept.
2. `Project File Name` empty → the old rule (Number-Organisation-Name) + revision, with a warning.
   No revision on the splash sheet → `XX` + a warning (the export never stops for it).
3. **Splash sheet**: chosen by the user from a dropdown of every sheet (Revit can't tell which one it is),
   remembered per model (by its name) in the button's pyRevit settings (`splash_sheets`).
4. **Closed models**: Transmittal opens the model in the background (detached, user worksets closed, nothing saved)
   to read its sheets, revisions and Project Information, then closes it. So both modes show the real name.
5. **Sheets**: Keep only the splash sheet (default) / Choose sheets to remove (splash locked) / Keep all sheets.
   Sheets are removed **in the exported copy only**, by sheet number, before "Delete views not on sheets" runs.
6. If the output folder already exists (same revision issued twice), ask before replacing it.
7. The Excel record gains **Splash sheet** and **Revision**. It does not list the removed sheets (owner's choice).

## Approaches considered
- Detect the splash sheet automatically (lowest number, or "Cover" in the name): rejected, offices name them differently.
- Sheets only for open models: rejected by the owner; closed models must work too (point 4).
