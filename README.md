# BAD Tools (pyRevit extension)

A small toolkit for Revit 2024 and later. One tab, **BAD Tools**:

| Panel ▸ Button | What it does |
|---|---|
| **Handover ▸ Transmittal** | Makes a clean, ISO 19650-named transmittal model with the worksets you choose removed, and an Excel record. Works with the open model, a model on a drive, or an ACC / BIM 360 cloud model. Central and your local file are never changed. |
| **Handover ▸ Export** | Export the sheets, views and schedules you tick to PDF (combined or grouped), DWG, images and Excel or CSV, named from their parameters. Saved export sets; Advanced settings for paper size, resolution and more. |
| **Parameters ▸ Shared Parameters** | See which shared parameters are loaded, pick categories from a list, and load, remove or regroup several at once. Works in projects and in the family editor. |
| **Parameters ▸ Add to Families** | Add shared parameters to families loaded in the project, without opening them. |
| **Fabric ▸ U-Value** | Check a wall, roof, floor or ceiling type against Approved Document L, find the insulation thickness it needs (Soprema, Knauf, Rockwool or generic), with fire and winter condensation checks. Can update the type's insulation layer. A design guide, not a certified calculation. |
| **About** | Version, what each tool does, **Check for updates**, **Report a problem**. |

Every window follows Revit's light or dark theme.

## Install

1. Download **[Install BAD Tools.bat](tools/Install%20BAD%20Tools.bat)**: on GitHub, open it and click **Download raw file**.
2. Double-click it. If Windows says "Windows protected your PC", click **More info ▸ Run anyway**.
3. Reopen Revit. The **BAD Tools** tab appears.

You need Revit 2024 or later and internet access. No admin rights. pyRevit is installed for you if it's missing.
If you had the older separate **Handover** or **Param** extensions, the installer removes them.
To update: **BAD Tools ▸ About ▸ Check for updates**, or run the .bat again.

## Develop

| Branch | Purpose |
|---|---|
| `dev` | Work in progress. Push from any device. |
| `main` | Released. Installed copies follow it. |

**The routine:** pull → edit on `dev` → run `tests\run_tests.ps1` → **pyRevit ▸ Reload** and test in Revit →
bump `__version__` in `lib/bonneytools/__init__.py` → commit and push `dev` → merge `dev` into `main` (release).

On a development PC, clone this repo with GitHub Desktop and add the folder that contains it in
**pyRevit ▸ Settings ▸ Custom Extension Directories**.

Why it's one extension: [docs/ADR-001-bonney-tools.md](docs/ADR-001-bonney-tools.md).
Tool designs: [docs/handover/](docs/handover/) and [docs/param/](docs/param/).

## Developer check: the API spike

`dev/Dev.panel` holds a test button that checks the Revit API calls Transmittal relies on. It's kept out of the ribbon.
To use it: move `dev/Dev.panel` into `BAD Tools.tab/`, restart Revit, click **BAD Tools ▸ Dev ▸ API Spike** from
the Home screen and pick a **copy** of a workshared model with at least 2 worksets. Move it back afterwards and
**don't commit it inside the tab folder**.

## Settings

| What | Where |
|---|---|
| Office naming rule | `config/naming.json` |
| Personal naming override | `%APPDATA%\Handover\naming.json` |
| Cloud region (`US` / `EMEA`) | pyRevit config, section `[Transmittal_config]`, option `cloud_region` |
| Last output folder | remembered automatically per user |
