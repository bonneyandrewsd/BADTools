# Handoff: Param (and Handover) — 2026-11-25

Read `CLAUDE.md` and `docs/ADR-001` … `ADR-005` for the full design. This note is the state of play.

## What we were doing
Building **Param**, a pyRevit extension (Revit 2024+) for shared parameters. It replaced the original plan
of Dynamo scripts (`..\Dynamo\SharedParameters\`, superseded). Param is a separate plugin from Handover
(owner's choice).

Features, in order of build:
1. **Shared Parameters** window (project): lists every parameter in the shared parameter file with its
   status; Ctrl/Shift select, pick categories from a checklist, Instance/Type, properties group, tick, Load.
2. Works **in the family editor** (same button, `context: zero-doc`).
3. **Add to Families** button: adds parameters to ticked families without opening them
   (`EditFamily` → add → `LoadFamily` with KeepProjectValues → close; one TransactionGroup).
4. **Remove ticked** in all three modes (asks first, counts values lost in projects).
5. **Change the properties group** of loaded parameters (v0.4.0).
6. **Light/dark restyle** (v0.5.0, not committed): Handover's theme system, own title bar, themed list/drop-down/tooltips,
   search placeholders, Load as the one blue button, Remove in red. Before/after images in `docs/ui-preview/`.

Also done along the way: an R11 shared parameter file draft, and both plugins pushed to private GitHub repos.

## Decisions made
- **No destination map.** The user picks categories every time, from a list, never typed (ADR-002).
- Match by **GUID**, never name. Never switch Instance/Type, never remove categories from a loaded
  parameter. The properties group *may* be changed (display only, values kept) — project and family
  editor only, **not** Add to Families, because rows there default to "Data" and would silently move
  parameters families already have (ADR-005).
- Office rule (guidance): doors/windows — if it changes on the component, it's a different **type**.
- Shared parameter file = the one set in Revit; Param restores the user's setting after use.
- Every button keeps a `context:` line in bundle.yaml; changing it needs a Revit restart.
- Releases: `tools\make_release_zip.ps1` builds `..\Releases\<Name>.extension.zip` from `main` with the
  folder already named correctly. Download link pattern:
  `https://github.com/bonneyandrewsd/<Name>/releases/latest/download/<Name>.extension.zip`
- Other devices: clone with GitHub Desktop **outside OneDrive** (e.g. `C:\Dev\revit\plugin\`), add that
  folder in pyRevit Custom Extension Directories, pull before work, push after.

## Files touched (this session's last change, commit 1d29d63 on `dev`)
- `lib/param/status.py` — `GROUP_DIFFERS` status, `group_differs()`, label "▲ Group to change".
- `lib/param/binder.py` — `_one()` moves the group via `InternalDefinition.SetGroupTypeId`; result
  label "extended" → "updated".
- `lib/param/families.py` — `_move_group()`, `MOVED` result, `move_groups=True` in the family editor only.
- `lib/param/dialog.py` — tooltip, summary counts, panel rule text per mode, family report line.
- `lib/param/__init__.py` — version 0.4.0.
- `docs/ADR-005-changing-properties-group.md` (new), `CLAUDE.md`.
- Earlier: everything under `lib/param/`, both pushbuttons, `tools/`, ADR-001..004.

## Git state
| Repo | Local | GitHub |
|---|---|---|
| Param | `dev` = 1d29d63 (v0.4.0), `main` = f3e8b57 | ecda5c9 (v0.3.0) — **not pushed** |
| Handover | `main` = `dev` = 062d686 (v0.10.0) | up to date |

This HANDOFF.md is not committed yet.

## What's left
1. **Test in Revit** (nothing below has been run in Revit yet): group change (project + family editor),
   Add to Families, Remove (all three modes), family-editor mode.
2. Merge `dev` → `main` in Param, push both branches.
3. Create GitHub Releases: Param v0.4.0 (rebuild the zip first), Handover v0.10.0, attaching the zips.
4. Decide the **rollout method** (owner said "not yet"); Handover installer's `REPO=` line is a placeholder.
5. Review the **R11 shared parameter draft** (`..\Shared Parameter Drafts\`) before it goes onto Q:.
6. Delete `..\Dynamo\SharedParameters\` once Param is confirmed working (ask the owner first).

## Exact next step
In Revit: **pyRevit ▸ Reload**, open a project with some shared parameters loaded, click **Param ▸ Shared
Parameters**, select a loaded parameter, choose a different **Properties group**, **Apply to selected**,
tick it, **Load ticked** — then check it moved in the Properties palette and that Ctrl+Z puts it back.
Repeat once in the family editor. Also check the new look: the window opens without errors, it can be dragged by the
title bar, resized from its edges and maximised by double-clicking the bar, and **Add to Families** opens too.
Then switch Revit to the dark theme and open it again. If all that works, commit and push `dev` in GitHub Desktop.
