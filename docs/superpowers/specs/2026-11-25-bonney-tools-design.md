# Bonney Tools: design

Date: 2026-11-25. Status: **approved by the owner 2026-11-25.**
This file moves into the new repo (`BonneyTools.extension/docs/`) during the build.

## Intent and why
Combine the two pyRevit extensions **Handover** and **Param** into one extension, **Bonney Tools**.
- **Why (owner):** fewer extensions in Revit, and less work to download, install and update.
- **Whose:** the owner's personal toolkit (they made it), used at work and at home.
- This reverses the earlier decision to keep Param as a separate plugin (recorded in the new ADR-001).

## Goals
1. One extension, one tab, one install, one update, one version number.
2. One consistent look: one shared theme (light/dark), one icon style, an About window.
3. Both tools behave exactly as they do today (Handover 0.11.1, Param 0.5.0).
4. Full git history of both projects kept.

## Non-goals
- No new features in either tool (they go on a list for after).
- The office naming rule is **not** changed or moved; `config/naming.json` stays as it is, inside the extension.
- The Dynamo folder and the shared parameter drafts are not part of this.
- No migration of Handover's remembered "Save to" folder (it is asked for once).

## Anti-goals (would be a failure even if it "works")
- Duplicate tabs or buttons on any PC (old + new installed together).
- Any loss of history or of the uncommitted Handover 0.11.1 / Param 0.5.0 work.
- Two copies of the theme drifting apart again.

## What colleagues see
```
[ Bonney Tools ]
  Handover          | Parameters                            | About
  [Transmittal]     | [Shared Parameters] [Add to Families] | [About]
```
- **Transmittal** is today's Handover button, renamed. Same window, same behaviour.
- **Shared Parameters** and **Add to Families**: unchanged behaviour.
- **About** (new, small themed window): Bonney Tools version; one line per tool; **Check for updates**; **Report a problem**
  (opens the GitHub issues page).
- All button icons redrawn in Handover's style (3D axo, green roofs, blue accent, light + dark PNGs), plus a Bonney Tools
  mark for About. Drawn by one `tools/make_icons.ps1`.
- Every screen and the transmittal record show **Bonney Tools 1.0.0** (not "Handover 0.11.1").

## Decisions (owner's)
| # | Decision |
|---|---|
| Name | Bonney Tools; tab "Bonney Tools"; repo `bonneyandrewsd/BonneyTools`; folder `BonneyTools.extension` |
| Repo | New repo importing both old repos' full history; old repos archived (read-only), not deleted |
| Visibility | Private until "complete" (below), then public |
| Version | One number for the whole extension, starting **1.0.0** |
| Ribbon | Panels Handover / Parameters / About; Handover's button renamed Transmittal |
| Naming rule | Unchanged, stays in the extension's `config/naming.json` |
| Old folders | Moved to `plugin/_archive/` (not deleted), only after Bonney Tools works in Revit |
| Icons | Redrawn in one style + a Bonney Tools mark |
| Installer | `tools/Install Bonney Tools.bat`; removes an old Handover/Param pyRevit install if found |
| Code layout | `lib/bonneytools/` shared; `lib/transmittal/`, `lib/param/` per tool; each keeps its own `txn` |
| Docs | One README, one CLAUDE.md; old ADRs to `docs/handover/`, `docs/param/`; new ADR-001 for the merge |
| Before | Commit + push waiting work in both old repos first |

**"Complete" (the switch to public):** Bonney Tools runs in Revit 2024 and 2026 (every button, light and dark);
Handover's open checks from HANDOFF.md pass (no worksets in output, links removed, no "Transmitted model" prompt,
Excel record opens); Param's group-change test passes; `Install Bonney Tools.bat` works on a second PC.

## Approaches considered (for carrying the history over)
1. **Chosen: move-then-merge.** In each old repo, on a branch, `git mv` every file into its new place (one commit per
   repo); then in the new repo merge both with `--allow-unrelated-histories`. Every file keeps its history
   (`git log --follow`). Needs only plain git.
2. Fresh repo with one "initial commit": simplest, but throws away both histories. Ruled out (owner, Q4).
3. `git filter-repo` path rewriting: cleanest history, but needs an extra tool not installed here. Not worth it.

## Target layout
```
BonneyTools.extension/
  Bonney Tools.tab/
    Handover.panel/Transmittal.pushbutton/      script.py, bundle.yaml (context: zero-doc), icons
    Parameters.panel/SharedParameters.pushbutton/  (context: zero-doc)
    Parameters.panel/AddToFamilies.pushbutton/     (context: doc-project)
    About.panel/About.pushbutton/                  (context: zero-doc)
  lib/
    bonneytools/   __init__.py (__version__ = "1.0.0", REPO_URL), theme.py, Theme.xaml, compat.py, about.py, AboutWindow.xaml
    transmittal/   Handover's code, minus theme/compat/__version__
    param/         Param's code, minus theme/compat/__version__
  config/naming.json
  dev/Dev.panel/Spike.pushbutton/   (not loaded: outside the .tab folder, as today)
  docs/  ADR-001-bonney-tools.md, handover/ (ADR-001..003), param/ (ADR-001..005), superpowers/specs/
  tools/ Install Bonney Tools.bat, install_bonney_tools.ps1, make_icons.ps1, make_release_zip.ps1
  README.md, CLAUDE.md, .gitignore, .gitattributes (keep the CRLF rules for .bat/.ps1)
```

## Shared code rules
- **Theme:** one `theme.py` + `Theme.xaml` = Handover's, plus Param's extra styles (ListBox rows, ComboBox, plain
  RadioButton, ToolTip, `DangerButton`) and the `Danger` colour. Light `Success` = #2A7430 (Param's darker green; passes
  4.5:1 on selected rows and white). `theme.load(xaml_path, icon=...)` takes the title-bar icon path from the caller,
  since each window shows its own tool's icon.
- **compat:** one `bonneytools/compat.py` (Handover's version: the superset). Tools import it from there.
- **txn:** stays separate (`transmittal/txn.py` handles background documents; `param/txn.py` doesn't).
- **Version:** only `bonneytools.__version__`. Handover's start page, the record ("Bonney Tools version") and Param read it.
- All code keeps working on IronPython 2.7 (Revit 2024 uses `IPY2712PR` here) and 3.4: no f-strings, `.format()`, `io.open`.

## About window
- Themed like the rest (`theme.load`), Bonney Tools mark in the title bar.
- **Check for updates:** if Bonney Tools was installed by the installer (a pyRevit-managed clone under
  `%APPDATA%\pyRevit\Extensions\BonneyTools.extension`), run `pyrevit extensions update BonneyTools` and say
  "Updated, click pyRevit > Reload" or show the error. If it's a **development copy** (any other folder, e.g. the
  owner's Desktop clone), don't run anything; say "This is a development copy: pull in GitHub Desktop, then Reload."
- **Report a problem:** opens `REPO_URL/issues` in the browser.

## Installer
`Install Bonney Tools.bat` + `install_bonney_tools.ps1`, based on Handover's (same 4 steps: pyRevit, attach, install
or update, startup update check). Added: before installing, if `%APPDATA%\pyRevit\Extensions\Handover.extension` or
`Param.extension` exists, remove it with `pyrevit extensions delete <name>` (fall back to deleting the folder), and say so.
`REPO=` holds `https://github.com/bonneyandrewsd/BonneyTools`. Works only once the repo is public (until then the
owner uses GitHub Desktop clones).

## Order of work
1. Commit and push waiting work: Handover 0.11.1 and Param 0.5.0 on `dev` in their own repos.
2. Create `BonneyTools` (private) and import both histories (approach 1); then the code changes on `dev`.
3. Owner fully restarts Revit (button folders change: Reload alone gives "Availability Command Load Failure").
4. Owner tests in Revit 2024 and 2026, light and dark.
5. Move the old folders to `plugin/_archive/`; archive the old GitHub repos.
6. When "complete" is met: make the repo public, merge to `main`, release 1.0.0.

## Checks outside Revit (the builder runs these)
- Every `.py` compiles on pyRevit's IronPython 2.7 (`IPY2712PR`) and 3.4 (`IPY342`) engines.
- Every window XAML renders to PNG in light and dark via `XamlReader.Parse` (the existing render scripts).
- `param/status.py` still imports and runs under CPython.
- `grep` finds no hex colours in Python or window XAML outside `theme.py`.

## Left to the builder
- Exact commit messages, branch names for the move commits, and the order of the small code edits.
- Icon artwork details within "Handover's style".
- Wording of About's lines and messages (plain, short, matching the existing tone).
