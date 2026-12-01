# Bonney Tools Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Combine the Handover and Param pyRevit extensions into one extension, Bonney Tools 1.0.0, with one tab, one shared theme, one version, one installer and both repos' full git history.

**Architecture:** A new git repo `BonneyTools.extension` is made by moving each old repo's files into the new layout (one commit per old repo) and merging both with `--allow-unrelated-histories`. Shared code (theme, compat, version, About) lives in `lib/bonneytools/`; each tool keeps its own package (`lib/transmittal/`, `lib/param/`). It is built outside pyRevit's view and swapped in at the end.

**Tech Stack:** pyRevit 6.4 (IronPython 2.7 `IPY2712PR` on Revit 2024, 3.4 `IPY342`), WPF XAML, PowerShell 5.1, git (Git Bash), CPython 3 (`py -3`) for plain-Python tests.

**Spec:** `docs/superpowers/specs/2026-11-25-bonney-tools-design.md` (both files move into the repo's `docs/` in Task 9).

Paths below are relative to `<plugin folder>\` (= `PLUGIN`).
`NEW` = `PLUGIN\BonneyTools.extension`. `HO` = `PLUGIN\Handover.extension`. `PA` = `PLUGIN\Param.extension`.

## Global Constraints
- Extension folder `BonneyTools.extension`; tab folder `Bonney Tools.tab`; repo `https://github.com/bonneyandrewsd/BonneyTools` (private until "complete").
- `bonneytools.__version__ = "1.0.0"`; it is the only version number. Screens and the record say `Bonney Tools 1.0.0`.
- Code runs on IronPython 2.7 and 3.4: no f-strings, no type hints, `.format()`, text-mode `io.open`.
- Colours only as theme keys (Bg, Surface, Hover, Input, Text, Muted, Faint, Border, BorderStrong, Accent, AccentHover, OnAccent, AccentText, AccentSoft, WarnBg, WarnText, Success, Danger, Scroll). No hex outside `bonneytools/theme.py`.
- Light `Success` = `#2A7430`; `Danger` = light `#B3261E`, dark `#FF8A80`.
- Every pushbutton `bundle.yaml` keeps a `context:` line (Transmittal `zero-doc`, Shared Parameters `zero-doc`, Add to Families `doc-project`, About `zero-doc`).
- `config/naming.json` and `naming.py` are not changed (owner: naming stays as it is).
- No behaviour change in either tool. No new features beyond About.
- `.bat`/`.ps1` keep CRLF (`.gitattributes`).
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Commit on `dev`; nothing goes to `main` in this plan.
- Never push, create or archive anything on GitHub without the owner's go-ahead in chat (Tasks 0, 2, 11 say where).

## Review Focus
1. **Old and new loaded together:** both define a `transmittal` and `param` package; pyRevit puts every extension's `lib` on `sys.path`, so the wrong copy could import. Expected: never both in pyRevit's folder at once (Task 10 swaps them in one step).
2. **Revit 2024 runs IronPython 2.7:** a 3.4-only construct breaks only on 2024. Expected: every task's check compiles on both engines.
3. **Dark theme after the theme merge:** Param's extra styles must still resolve in Handover's windows and vice versa. Expected: all 5 windows render in light and dark (Tasks 3–5, 7).
4. **About on a development copy:** "Check for updates" must not run `pyrevit extensions update` on the owner's GitHub Desktop clone. Expected: `is_dev_copy` test in Task 7.
5. **Settings keyed by button name:** pyRevit stores Handover settings in `[Handover_config]`; renaming the button to Transmittal starts `[Transmittal_config]`. `last_output` is forgotten once (accepted). `cloud_region` would also reset, but it isn't set on this PC (checked). Expected: noted in CLAUDE.md (Task 9), no code.

---

### Task 0: Save the waiting work in both old repos

**Files:** none edited. Commits in `HO` and `PA` on `dev`.

- [ ] **Step 1:** In `HO`: `git add -A` then commit `"v0.11.1: light/dark UI, dialog polish (focus ring, press feedback, reveal)"`. In `PA`: `git add -A` then commit `"v0.5.0: light/dark theme, own title bar, themed list and controls"`.
- [ ] **Step 2:** `git -C HO status --short` and `git -C PA status --short` print nothing.
- [ ] **Step 3:** Ask the owner to push `dev` in both repos (GitHub Desktop ▸ Push origin), or push with `git push` if they say so. Expected: GitHub Desktop shows no unpushed commits.

### Task 1: Move-commits in each old repo

**Files (git mv only, on a new branch `bonneytools-move` from `dev` in each repo):**
- HO: `Handover.tab/Transmittal.panel/Handover.pushbutton/` → `Bonney Tools.tab/Handover.panel/Transmittal.pushbutton/`; `docs/ADR-*.md` and `docs/ui-preview/` → `docs/handover/`; `CLAUDE.md` → `docs/handover/CLAUDE-handover.md`; `tools/install_handover.ps1`, `tools/Install Handover.bat`, `tools/make_icon.ps1`, `tools/make_release_zip.ps1`, `lib/`, `config/`, `dev/`, `README.md`, `.gitignore`, `.gitattributes` stay where they are.
- PA: `Param.tab/Parameters.panel/` → `Bonney Tools.tab/Parameters.panel/`; `docs/ADR-*.md`, `docs/ui-preview/` → `docs/param/`; `CLAUDE.md` → `docs/param/CLAUDE-param.md`; `HANDOFF.md` → `docs/param/HANDOFF-param.md`; `tools/make_icon.ps1` → `tools/make_icon_param.ps1`; `git rm` `tools/make_release_zip.ps1` (identical to Handover's), `.gitignore`, `.gitattributes`; `lib/param/` stays.

- [ ] **Step 1:** Do the moves in HO, commit `"Move files into the Bonney Tools layout"`.
- [ ] **Step 2:** Do the moves in PA, commit the same message.
- [ ] **Step 3:** Check: `git -C HO ls-files` and `git -C PA ls-files` have no path in common (pipe both through `sort | comm -12`). Expected: empty.

### Task 2: Create the new repo with both histories

**Files:** creates `NEW` (git repo). Adds to `NEW/.gitignore` the Param-only line `~$*`.

- [ ] **Step 1:** `git init NEW`, `git -C NEW checkout -b dev`, `git -C NEW remote add handover HO`, `git -C NEW remote add param PA`, fetch both.
- [ ] **Step 2:** `git -C NEW merge handover/bonneytools-move`, then `git -C NEW merge --allow-unrelated-histories param/bonneytools-move -m "Bring in Param with its history"`. Append `~$*` (Excel lock files) to `.gitignore`, commit.
- [ ] **Step 3:** Verify history: `git -C NEW log --follow --oneline -- lib/param/status.py` and `-- lib/transmittal/exporter.py` each list commits from before today. Expected: more than one line each.
- [ ] **Step 4:** `git -C NEW remote remove handover` and `param`.
- [ ] **Step 5:** Owner creates an **empty private** repo `BonneyTools` on github.com (no README). Then `git -C NEW remote add origin https://github.com/bonneyandrewsd/BonneyTools.git`; owner pushes `dev` (GitHub Desktop ▸ Add existing repository ▸ `NEW` ▸ Publish). Do not push without the owner's go-ahead.

### Task 3: Shared package `lib/bonneytools`

**Files:**
- Create: `NEW/lib/bonneytools/__init__.py`, `NEW/tests/test_theme.py`, `NEW/tests/run_tests.ps1`
- Move: `lib/transmittal/theme.py`, `lib/transmittal/Theme.xaml`, `lib/transmittal/compat.py` → `lib/bonneytools/` (git mv)
- Modify: `lib/bonneytools/theme.py`, `lib/bonneytools/Theme.xaml`

**Interfaces:**
- Produces: `bonneytools.__version__ = "1.0.0"`; `bonneytools.REPO_URL = "https://github.com/bonneyandrewsd/BonneyTools"`; `bonneytools.EXT_ROOT` (absolute path of `BonneyTools.extension`);
  `bonneytools.theme.load(xaml_path, icon_dir, dark=None) -> unicode` (fills `<!--THEME-->` with brushes + Theme.xaml; `__ICON__` with `icon_dir\icon.png` or `icon.dark.png`, `&` escaped);
  `bonneytools.theme.is_dark() -> bool`; `bonneytools.theme.brush(window, key)`; `bonneytools.theme.PALETTES`;
  `bonneytools.compat` = Handover's `compat.py` unchanged.

- [ ] **Step 1: Write `tests/test_theme.py`** (plain asserts, runs with `py -3 tests/test_theme.py` from `NEW`, adds `lib` to `sys.path`):
  - `test_palettes_match`: `set(PALETTES["light"]) == set(PALETTES["dark"])` and contains `"Danger"`.
  - `test_values`: light `Success == "#2A7430"`, light `Danger == "#B3261E"`, dark `Danger == "#FF8A80"`.
  - `test_load_fills_markers`: for `dark in (False, True)`, `load("lib/param/ParamWindow.xaml", "Bonney Tools.tab/Parameters.panel/SharedParameters.pushbutton", dark)` has no `<!--THEME-->`, no `__ICON__`, contains `x:Key="DangerButton"` and an existing icon file path ending `icon.dark.png` when dark.
  - `test_keys_used_exist`: every `{StaticResource X}`/`{DynamicResource X}` in all `lib/**/*.xaml` is a palette key or an `x:Key` defined in `Theme.xaml` or in that file.
- [ ] **Step 2:** Run it. Expected: FAIL (`bonneytools` not found).
- [ ] **Step 3:** Create `__init__.py` (values above; `EXT_ROOT` from `__file__`, two levels up). In `theme.py`: delete `_BUTTON`; add `"Danger"` to both palettes, light `Success` → `#2A7430`; give `load` the `icon_dir` parameter. Append to `Theme.xaml` the block from `PA/lib/param/Theme.xaml` that starts at `<!-- Param only` (rename its comment to `<!-- List, drop-down, plain radio, tooltip, danger button -->`). Then `git rm lib/param/theme.py lib/param/Theme.xaml lib/param/compat.py`.
- [ ] **Step 4:** Run the test. Expected: PASS. (`test_keys_used_exist` may still fail only until Tasks 4–5 rewire the windows; it must pass by the end of Task 5.)
- [ ] **Step 5:** Create `tests/run_tests.ps1`: runs `py -3` on each `tests/test_*.py`, then compiles every `lib/**/*.py` and `Bonney Tools.tab/**/*.py` on both `IPY2712PR` and `IPY342` (same method as the scratch `pcheck.ps1`: load the engine DLLs, AssemblyResolve to already-loaded assemblies, `CreateScriptSourceFromFile(...).Compile()`), printing `FAILED <file>` lines and exiting 1 on any failure.
- [ ] **Step 6:** Commit `"Shared bonneytools package: one theme, compat and version"`.

### Task 4: Rewire Transmittal (Handover)

**Files:**
- Modify: `lib/transmittal/__init__.py` (remove `__version__`), `lib/transmittal/dialog.py`, `lib/transmittal/log.py`, every `lib/transmittal/*.py` that does `from transmittal import ... compat` (cleanup, cloud, links, sources, dialog, log, exporter, revit_io, worksets: grep), `Bonney Tools.tab/Handover.panel/Transmittal.pushbutton/script.py`, `.../bundle.yaml` (`title: Transmittal`), `dev/Dev.panel/Spike.pushbutton/script.py`.

**Interfaces:** Consumes Task 3's `theme.load(xaml_path, icon_dir)`, `bonneytools.__version__`, `bonneytools.compat`.

- [ ] **Step 1:** Create `tests/test_no_leftovers.py`: no file under `lib/transmittal` or `lib/param` contains `from transmittal import` + `compat`/`theme`/`__version__`, or `"Handover {}"`, or `"Handover version"`. Run: FAIL.
- [ ] **Step 2:** Replace those imports with `from bonneytools import __version__, compat, theme` (only what each file uses). `dialog.py`: `_ICONS = os.path.join(bonneytools.EXT_ROOT, "Bonney Tools.tab", "Handover.panel", "Transmittal.pushbutton")`, every `theme.load(X)` → `theme.load(X, _ICONS)`; start page text `"Bonney Tools {}".format(__version__)`. `log.py`: `"Revit / Bonney Tools version"` row and `["Bonney Tools version", __version__]`.
- [ ] **Step 3:** Run `tests/run_tests.ps1`. Expected: all PASS except `test_keys_used_exist` for Param files.
- [ ] **Step 4:** Render SourcePicker, TransmittalDialog, ResultDialog in light and dark (scratch `render.ps1` adapted: theme from `lib/bonneytools`). Expected: same as today's renders; start page footer reads `Bonney Tools 1.0.0`.
- [ ] **Step 5:** Commit `"Transmittal uses the shared theme and version"`.

### Task 5: Rewire Param

**Files:** Modify `lib/param/__init__.py` (remove `__version__`), `lib/param/dialog.py`, files importing `compat` from `param` (grep), both Parameters pushbutton `script.py`s.

- [ ] **Step 1:** `tests/test_no_leftovers.py` already covers `param`; add `tests/test_status.py`: `from param import status` imports under CPython and every `LABELS` colour is a palette key. Run: FAIL until rewired.
- [ ] **Step 2:** Imports from `bonneytools`; `dialog.py` `theme.load(XAML, _ICONS)` with `_ICONS` = `Bonney Tools.tab/Parameters.panel/SharedParameters.pushbutton`. If Param shows a version anywhere, it reads `bonneytools.__version__`.
- [ ] **Step 3:** `tests/run_tests.ps1`: all PASS (including `test_keys_used_exist`).
- [ ] **Step 4:** Render ParamWindow (scratch `param_render.ps1`) light and dark. Expected: same as the approved preview.
- [ ] **Step 5:** Commit `"Param uses the shared theme"`.

### Task 6: Ribbon order

**Files:** Create `Bonney Tools.tab/bundle.yaml`:
```yaml
layout:
  - Handover
  - Parameters
  - About
```
- [ ] **Step 1:** Create it. Check `title:` in `Transmittal.pushbutton/bundle.yaml` is `Transmittal` and its tooltip's first line is unchanged.
- [ ] **Step 2:** Commit `"Ribbon: Handover, Parameters, About"`. (Checked in Revit in Task 10.)

### Task 7: About window

**Files:** Create `lib/bonneytools/about.py`, `lib/bonneytools/AboutWindow.xaml`, `Bonney Tools.tab/About.panel/About.pushbutton/{script.py,bundle.yaml}`, `tests/test_about.py`.

**Interfaces:**
- Produces: `about.is_dev_copy(ext_root, appdata) -> bool` (False only when `normcase(normpath(ext_root)) == normcase(join(appdata, "pyRevit", "Extensions", "BonneyTools.extension"))`);
  `about.find_pyrevit(appdata) -> str or None` (first `pyrevit.exe` found in the folders of `os.environ["PATH"]`, else `appdata\pyRevit-Master\bin\pyrevit.exe` if it exists);
  `about.show()` (opens the window).
- Copy (exact): title `About Bonney Tools`; lines `Transmittal: makes a clean, ISO 19650-named transmittal model and an Excel record.`, `Shared Parameters: load shared parameters onto the categories you pick, in projects and families.`, `Add to Families: add shared parameters to loaded families without opening them.`; dev message `This is a development copy. Pull the latest in GitHub Desktop, then click pyRevit ▸ Reload.`; success `Updated. Click pyRevit ▸ Reload to use the new version.`; failure `The update didn't work:` + first 400 chars of pyrevit's output.

- [ ] **Step 1: Write `tests/test_about.py`:** `is_dev_copy("C:/x/BonneyTools.extension", "C:/A") is True`; `is_dev_copy("C:/A/pyRevit/Extensions/BonneyTools.extension", "C:/A") is False`; same with different case and a trailing slash is False; `find_pyrevit` returns the `pyRevit-Master` path when PATH lacks pyrevit and that file exists (use a temp dir).
- [ ] **Step 2:** Run: FAIL.
- [ ] **Step 3:** Implement `about.py`. `show()`: `forms.WPFWindow(theme.load(XAML, _ICONS), literal_string=True)` with version text `Bonney Tools {}`; Check for updates → if `is_dev_copy` show dev message; else run `[find_pyrevit(), "extensions", "update", "BonneyTools"]` via `subprocess` (no shell), show success/failure; Report a problem → `os.startfile(REPO_URL + "/issues")`. `AboutWindow.xaml` follows `ResultDialog.xaml`'s frame (own title bar, footer with `Close`, `Report a problem`, primary `Check for updates`). `script.py`: `from bonneytools import about; about.show()`. `bundle.yaml`: title `About`, tooltip `Version, what each tool does, and updates.`, `context: zero-doc`.
- [ ] **Step 4:** `tests/run_tests.ps1`: all PASS. Render AboutWindow light and dark.
- [ ] **Step 5:** Commit `"About window with update check"`.

### Task 8: One icon style

**Files:** Create `tools/make_icons.ps1` (from `tools/make_icon.ps1`, Handover's); `git rm tools/make_icon.ps1 tools/make_icon_param.ps1`. Writes `icon.png` + `icon.dark.png` (96×96, transparent) into all four pushbutton folders.

- [ ] **Step 1:** Keep Handover's drawing for Transmittal unchanged. Add, in the same axo style and palette: **Shared Parameters** = an axo tag/label shape with three ticked lines; **Add to Families** = an axo box (family) with a blue `+`; **About** = the Bonney Tools mark: a stepped axo block forming a `B`, green top, blue edge.
- [ ] **Step 2:** Run the script; open all 8 PNGs. Expected: same line weight, palette and light/dark pairing as Transmittal's; readable at 16 px (check a 16 px downscale).
- [ ] **Step 3:** Commit `"One icon style for all buttons"`.

### Task 9: Installer and documents

**Files:**
- Rename: `tools/Install Handover.bat` → `tools/Install Bonney Tools.bat`, `tools/install_handover.ps1` → `tools/install_bonney_tools.ps1`.
- Create: `docs/ADR-001-bonney-tools.md`, `README.md` (replace), `CLAUDE.md` (merged from `docs/handover/CLAUDE-handover.md` + `docs/param/CLAUDE-param.md`, then delete those two); move the spec and this plan into `docs/superpowers/`.

- [ ] **Step 1:** Installer: all user-facing "Handover" → "Bonney Tools"; extension name `BonneyTools`; `REPO=https://github.com/bonneyandrewsd/BonneyTools`; new step before install: for `Handover`, `Param`, if `%APPDATA%\pyRevit\Extensions\<n>.extension` exists, run `pyrevit extensions delete <n>`, then remove the folder if still there, printing `Removed the old <n> extension.`
- [ ] **Step 2:** Check: `[System.Management.Automation.Language.Parser]::ParseFile(...)` reports no errors for the `.ps1`; `file` shows CRLF for both tools files.
- [ ] **Step 3:** Docs. ADR-001: context (two extensions), decision (owner's table from the spec), consequences (one install, restart once, settings keyed by button name reset once, reverses "Param separate"). README: what it is, the three buttons, install (the .bat, once public; GitHub Desktop clone + Custom Extension Directory until then). CLAUDE.md: Handover's + Param's notes merged under one layout section; theme rules now point at `lib/bonneytools`; IronPython 2.7 on Revit 2024; `tests/run_tests.ps1`; the `[Handover_config]` → `[Transmittal_config]` note.
- [ ] **Step 4:** `tests/run_tests.ps1` passes. Commit `"Installer and documents for Bonney Tools"`.

### Task 10: Swap in and test in Revit (owner)

- [ ] **Step 1:** Owner closes **all** Revit windows. Move `HO` and `PA` into `PLUGIN\_archive\` (create it). Expected: `PLUGIN` holds `BonneyTools.extension` and no other `*.extension`.
- [ ] **Step 2:** Owner opens Revit 2024 and a model. Expected: one **Bonney Tools** tab with Handover ▸ Transmittal, Parameters ▸ Shared Parameters, Add to Families, About ▸ About; no Handover or Param tabs.
- [ ] **Step 3:** Owner runs the checks: every button opens; Transmittal start page shows `Bonney Tools 1.0.0`; a full export (no worksets in output, links removed, no "Transmitted model" prompt, Excel record opens, record says `Bonney Tools version 1.0.0`); Param group-change test; About ▸ Check for updates shows the development-copy message. Repeat opening each window in dark theme, and in Revit 2026.
- [ ] **Step 4:** Rollback if anything fails to open: close Revit, move `HO`/`PA` back, move `NEW` to `_archive`, reopen Revit; paste the pyRevit error into the chat.

### Task 11: Finish (owner's go-ahead for each)

- [ ] **Step 1:** Commit any fixes from Task 10; owner pushes `dev`.
- [ ] **Step 2:** Owner archives `bonneyandrewsd/Handover` and `bonneyandrewsd/Param` on github.com (Settings ▸ Archive this repository).
- [ ] **Step 3:** Update `PLUGIN\HANDOFF.md` to point at `BonneyTools.extension` and list what remains for "complete" (Revit 2025/2026 runs, home-PC install once public).
