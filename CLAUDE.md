# BAD Tools: notes for Claude

Read this first in any new session. It carries the decisions made while building the tools.

## What this is
**BAD Tools** is the owner's personal pyRevit toolkit (used at work and at home) for Revit **2024 and later**.
Renamed from Bonney Tools on 2026-11-26 (tab, windows, repo `BADTools`, folder `BADTools.extension`); only the
Python package keeps its old name, `lib/bonneytools`.
This folder IS the extension and the git repo (`bonneyandrewsd/BADTools`, public since 2026-12-01).
Going public, the history was restarted as one commit with office and personal details removed (the office code
is `ABC` in examples); the old history is in `plugin\_archive\BADTools-history-before-public-2026-12-01.bundle`, never pushed.
Commits use the GitHub noreply email. Keep office names, server paths and user names out of the repo.
It replaced two separate extensions, Handover and Param, on 2026-11-25 (`docs/ADR-001-bonney-tools.md`); their full
git history is in this repo and their design records are in `docs/handover/` and `docs/param/`.

One tab, **BAD Tools**, four panels:
- **Handover ▸ Transmittal**: a clean, ISO 19650-named transmittal .rvt with chosen worksets removed, and an Excel record.
  Never syncs or writes to central. Defaults (owner's choice): included worksets merged into one model with no worksets
  (two-pass export: delete excluded, save temp, reopen with DetachAndDiscardWorksets, save; "Keep worksets" turns it off);
  links, imports and point clouds removed (option: bundle linked models into a Links folder); never IsTransmitted.
  Name = Project Information `Project File Name` + the chosen **splash sheet**'s current revision (e.g.
  `24017-ABC-XX-ZZ-M3-A-0001-P03`); other sheets removed from the output by number (default: keep only the splash).
  Closed models are opened briefly in the background to read sheets (`sheets.read_closed`).
  **Remove by Mark** (`marks.py`, added 2026-12-02): elements whose instance Mark exactly equals one of the
  comma-separated values (capitals ignored, never partial: door D10 is safe from "D1") are deleted after the
  worksets step, with or without worksets. Not remembered between runs (owner's choice). The record lists
  them by category, plus unmarked elements lost with them (hosted), and warns if none matched.
  **Remove by category** (`categories.py`, added 2026-12-10): a fixed list of building categories, ticked in
  pyRevit's list picker (a closed model is read with its worksets closed, so "what's in this model" can't be
  known). Whole categories, runs after Mark in the same step, not remembered between runs. Both count
  what is really gone after the commit (`cleanup.delete_counted`); anything Revit kept is a warning.
  Errors Revit can't fix by deleting elements undo only that step (`QuietFailures` rolls it back, no
  pop-up) and Revit's own words go in the record; the done screen lists the first 4 warnings in full.
  Design: `docs/handover/ADR-001..004`.
- **Handover ▸ Export** (projects, added 2026-12-15, `lib/sheetexport/`): tick sheets, views and schedules (three
  tabs), then outputs: PDF (Revit's own exporter, each file a one-view "combined" export so it takes our name), DWG
  (saved setup or Revit's defaults, `MergedViews`, the `.pcp` Revit writes is deleted), image (Revit names it
  `<path> - Sheet - …`, renamed after), schedules (cell text split into title / headings / data by `tables.split`, written plain by
  `transmittal.xlsx.save_tables`: bold headings, fitted widths capped at 40 so long text wraps, no colours (owner's
  choice), or CSV with one BOM).
  Names are `{Parameter Name}` patterns (one for sheets, one for views/schedules), `names.render` cleans them;
  PDFs combine per sheet, all, or per group (sheet set or any sheet parameter; views = group "Views"). A parameter
  name can exist twice on one element (a sheet's own "Sheet Number" and the empty one every view has): an empty
  value never replaces a filled one (`collect.element_values`). Ticking a sheet ticks its schedules. Export sets
  are JSON in Extensible Storage on one DataStorage element (`storage.py`, schema id never to change); the last
  settings and folder are per user in `[Export_config]`. Exporting never changes the model. Design:
  `docs/superpowers/specs/2026-12-15-export-design.md`.
  Two name boxes (sheets; views and schedules) always shown, used by every format; "+ Add parameters" takes
  several at once (`names.join_pieces`). Saved file names are per user, any project (`namings` in
  `[Export_config]`), unlike export sets (in the model). Title blocks are read in one pass (`_title_blocks`: a
  search per sheet took 15 s for 53 sheets). A single `doc.Export` of a 3D view in a big model can take many
  minutes with Revit "Not Responding" (16 Dec 2026, owner had to force-close): Export asks before including 3D
  views. Cancel only works between files.
  **Advanced settings** (`advanced.py` pure + `AdvancedWindow.xaml`, added 2026-12-16): PDF paper size/orientation,
  centred or bottom-left, fit or zoom %, vector dpi and raster quality, what to hide; image fit-to-pixels; DWG version,
  shared coordinates, xrefs (version/coordinates only with Revit's defaults: a saved setup keeps its own). Values
  are Revit enum names; `advanced.DEFAULTS` = how Export worked before (owner: "I like how the output is set up").
  Saved with the export set and last settings; `advanced.clean()` repairs old or partial saves. Each Revit property
  is set only if that Revit version has it (`outputs._set`). Enter no longer starts an export.
- **Parameters ▸ Shared Parameters** (projects and the family editor) and **Add to Families** (projects): load, remove and
  regroup shared parameters. Design: `docs/param/ADR-001..005`. Key rules: the user picks categories from a list (no
  destination map); match by GUID, never name; never switch Instance/Type or remove categories of a loaded parameter; the
  properties group may change (project and family editor only); Type refused for Rooms, Areas, Spaces, Sheets, Views,
  Project Information. An "In project" ✓ column; project parameters not in the chosen file (shared, or ordinary
  ones marked "(not shared)") are listed last and can be removed (projects only, not the family editor; ordinary
  ones by deleting their element, found by ElementId as they have no GUID). The window has three modes (PROJECT, FAMILY, ADD_TO_FAMS) in `lib/param/dialog.py`.
- **Fabric ▸ U-Value** (projects, added 2026-12-01): reads a wall/roof/floor/ceiling type's layers, calculates U to
  BS EN ISO 6946 as applied by BR 443 (2019), checks Approved Document L (England, 2021 and 2026 editions, Vol 1 and 2),
  finds the insulation thickness, fire line by height (Reg 7(2) / ADB), single winter condensation check, and updates
  **only the insulation layer** (width + material) of the type. A design guide, not a certified calc.
  Design: `docs/superpowers/specs/2026-12-01-u-value-design.md`; plan: `docs/superpowers/plans/2026-12-01-u-value.md`.
  Data (owner-edited, every number with a `source`): `config/uvalue/` regulations, materials, insulation, conditions,
  presets. Out of v1: ground floors, monthly condensation, light steel frame, wall-tie ΔU, rainscreen brackets.
  Logic is plain Python (`calc`, `targets`, `fire`, `condensation`, `model`, `data`), tested without Revit; `dialog`
  only draws `model.evaluate()`. **Every calc module starts with `from __future__ import division`**: IronPython 2.7
  makes 90/1000 = 0 (tests/test_uvalue_ipy.ps1 runs the maths on 2.7).
- **About**: version, one line per tool, Check for updates, Report a problem.

## The owner
An architect / BIM user, not a software developer. Explain steps plainly, with concrete examples and click-by-click
instructions for GitHub Desktop and pyRevit. Show what a UI change will look like (rendered PNGs) before changing it.

## Where it lives
- Working copy: `Desktop/software/revit/plugin/BADTools.extension` (OneDrive). pyRevit's Custom Extension Directory
  is `...\Desktop\software\revit\plugin`, so **every `*.extension` folder there is loaded**. The old Handover and Param
  folders must not sit next to this one (both define `transmittal`/`param` packages): they go in `plugin\_archive\`.
- The installer pins pyRevit to the tested release (`$PyRevitTag` in `tools/install_bad_tools.ps1`, 6.4.0). Move it
  to a newer pyRevit (7.1 is out) only after testing every button on it here.
- Main machine: the Windows desktop PC (Revit 2024/2025/2026, pyRevit 6.4). Git: GitHub Desktop, or `git` in Git Bash.
  `gh` is not installed.
- `.gitattributes` keeps `.bat`/`.ps1` in CRLF. Don't remove it.

## Code rules
- **Revit 2024 here runs IronPython 2.7** (`IPY2712PR`); other setups run 3.4 (`IPY342`). Code must work on both:
  no f-strings, no type hints, `.format()`, text-mode `io.open`.
- `lib/bonneytools/` is shared: `__version__` (the only version number), `REPO_URL`, `EXT_ROOT`, `theme`, `compat`,
  `about`. Each tool keeps its own package (`lib/transmittal/`, `lib/param/`) and its own `txn.py` (Transmittal's handles
  background documents).
- `compat.id_value()` for ElementIds (Revit 2026 removed `IntegerValue`). `GroupTypeId`/`ForgeTypeId`, never
  `BuiltInParameterGroup`. Revit API namespaces matter (e.g. `PanelScheduleSheetInstance` is in `DB.Electrical`): a wrong
  import breaks the whole button.
- Background docs: `txn.run()` and always close docs in `finally`. Revit failures during an export (warnings, and
  errors fixable by "Delete Element(s)", e.g. dimensions on removed worksets) are handled by `txn.QuietFailures(app)`
  (app-wide FailuresProcessing, background docs only) and listed in the record. Owner-confirmed: no pop-ups. Revit knowledge stays in one module each (cloud cache
  in `cloud.py`, naming in `naming.py`).
- Errors: every button shows failures in `bonneytools.problem` (plain message + "Details for support" with versions,
  model type, start option and traceback, and Copy details); `problem.unexpected()` replaces pyRevit's red window.
  Simple notices ("Enter a file name", "Cancelled") stay `forms.alert`.
- Transmittal from an open **central file**: the temp snapshot is refused (CannotOpenBothCentralAndLocal), so it is
  NOT fixable by marking it transmitted (tried 26 Nov 2026: still refused). So "The open model" on a central opened
  directly stops at the start with steps (`dialog.OPEN_CENTRAL`). Outputs are always set to not transmitted.
  `BasicFileInfo.IsCentral` is true for locals too: don't use it.
- Param's list rows are built in code (no WPF data binding to IronPython objects).
- Resizable list columns: `bonneytools.columns.Columns` gives the heading and every row (separate Grids) the same
  widths and adds `ColumnGrip` drag lines (Theme.xaml); used by Export and Shared Parameters. U-Value's table is one
  Grid, so it uses GridSplitters with the same style. Tool windows (Export, Transmittal, U-Value, Param) resize.
  They reopen at the last size (`bonneytools.winsize.remember`, `[BADTools_windows]`; size only, never position,
  so a missing second monitor can't hide a window).
- **Every button keeps a `context:` line** in bundle.yaml (Transmittal, Shared Parameters, About: `zero-doc`; Add to
  Families, U-Value, Export: `doc-project`). Adding/removing a context, or moving/renaming a button folder, needs a **Revit restart**:
  Reload alone gives "Availability Command Load Failure".
- pyRevit stores per-button settings under the button's name: Transmittal's are in `[Transmittal_config]` (before the
  merge, `[Handover_config]`: `last_output` was asked for again once). `cloud_region` (`US`/`EMEA`) lives there too.

## Look and light/dark mode
- Every window XAML has a `<!--THEME-->` marker in `Window.Resources`. `bonneytools.theme.load(xaml, icon_dir)` fills it
  with the brushes for Revit's theme (`UIThemeManager`, light if unknown) plus the shared styles in
  `lib/bonneytools/Theme.xaml`, and puts the button's icon in the title bar. Windows draw their own title bar (WindowChrome).
- Colours are theme keys only (Bg, Surface, Text, Muted, Accent, AccentText, WarnText, Success, Danger, ...); code sets
  them with `SetResourceReference` or `theme.brush()`. **Never a hex value outside `theme.py`** (a test checks).
  Light `Success` is #2A7430 so it reads on selected list rows.
- One primary (blue) button per window. Keyboard focus = the 2px `ring` in the Button template. Motion: one easing
  (`EaseOut`, ExponentialEase exponent 6); press scale in Theme.xaml; fade-ins via `transmittal.dialog._reveal()`;
  both skipped when Windows animations are off (they are on the main PC). Hover colours stay instant on purpose.
- Icons: `tools/make_icons.ps1` draws all buttons in one 3D-axo style (light + dark PNGs). Dialog glyphs are Segoe
  MDL2 Assets (folder = `&#xED25;`).

## Checks without Revit
- `powershell -NoProfile -STA -ExecutionPolicy Bypass -File tests\run_tests.ps1`: the plain-Python tests
  (`tests/test_*.py`, CPython) and a compile of every .py on both IronPython engines. Run it after every change.
- To see a window without Revit, render its XAML to PNG with `XamlReader.Parse` after filling `<!--THEME-->` and removing
  `Click=`/`TextChanged=`/`SelectionChanged=`/`PreviewKeyDown=` attributes. Keep `Window.Resources` attached.
- Everything else is tested by the owner in Revit: **pyRevit ▸ Reload**, then the button.

## Layout
```
BAD Tools.tab/            bundle.yaml (panel order), Handover.panel, Parameters.panel, About.panel
lib/bonneytools/             shared: __init__ (version), theme.py + Theme.xaml, compat, about + AboutWindow.xaml
lib/transmittal/             Transmittal: dialog (+3 XAML), sources, exporter, worksets, cleanup, naming, links, cloud, log, xlsx, ...
lib/param/                   Parameters: dialog + ParamWindow.xaml, spfile, project, status, binder, families, txn
lib/sheetexport/             Export: names, sets (pure); collect, outputs, storage, run; dialog + 2 XAML
lib/uvalue/                  U-Value: data, calc, targets, fire, condensation, model (pure); revit_io, txn, dialog + XAML
config/naming.json           the office naming rule (unchanged by the merge)
config/uvalue/               U-Value data: regulations, materials, insulation, conditions, presets (JSON)
tests/                       run_tests.ps1, compile_check.ps1, test_*.py
tools/                       Install BAD Tools.bat, install_bad_tools.ps1, make_icons.ps1, make_release_zip.ps1
dev/Dev.panel/               API spike button, not loaded. Never commit it inside the .tab folder.
docs/                        ADR-001-bonney-tools, handover/, param/, superpowers/ (spec and plan of the merge), ui-preview/
```

## Workflow
- Branches: `dev` = work in progress; `main` = released (installed copies follow `main`).
- Release = bump `bonneytools.__version__`, merge `dev` into `main`, optionally `tools/make_release_zip.ps1`.
- "Complete" (switch the repo to public): runs in Revit 2024 and 2026 (every button, light and dark); Transmittal's
  open checks pass (no worksets in output, links removed, no "Transmitted model" prompt, Excel record opens);
  Param's group-change test passes; `Install BAD Tools.bat` works on a second PC.

## Open items
- Is Originator `Organization Name` or a shared parameter? (`config/naming.json`)
- Not yet covered in Revit: 2025/2026, all three model types (standalone, file-server central, ACC cloud), link
  bundling, the fast→safe fallback.
- Confirm pyRevit's update at startup really updates extensions (About ▸ Check for updates covers it either way).
