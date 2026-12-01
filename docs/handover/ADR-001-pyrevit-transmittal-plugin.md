# ADR-001: pyRevit Transmittal Plugin with Workset Selection

**Status:** Proposed (rev 2)
**Date:** 2026-11-24
**Deciders:** Plugin owner (you), BIM lead / anyone who approves tools for the shared extension

**Changes in rev 2:**
- ISO 19650-style file naming built from model parameters
- Optional purge of unused elements and deletion of views that aren't on sheets
- ACC/BIM 360 cloud models supported in both modes
- Live mode includes your unsynced work
- Linked models are bundled into the transmittal
- A faster method for large models, with automatic fallback

---

## Context

We need a transmittal tool, built in Python on pyRevit, that:

- runs on **Revit 2024 and every later version** (2025+ moved Revit to .NET 8)
- produces a **clean, standalone .rvt** ready to send out, plus its **linked models**
- lets the user **pick which worksets to keep or remove**, without manually detaching, closing worksets and saving by hand first
- can **purge unused** elements and **delete views that aren't on sheets** (both optional)
- names the output following **ISO 19650-style naming**, using values read from the model's parameters
- works in **two ways**:
  1. **Closed model**: from the Revit Home screen. The user picks a model from a **file server or ACC/BIM 360**, then chooses the output folder and worksets.
  2. **Live model**: with the model open. Same dialog, and it **includes the user's unsynced work**.
- is **shared with other people** and must be safe on workshared models (file server and cloud) that others are working in at the same time, and on standalone models

### Forces and constraints

| Force | Implication |
|---|---|
| Other people are working in the central model | Never sync, borrow, relinquish or write to central. Work only on a **detached copy**. |
| Closing a workset ≠ removing it | A workset that is closed when you save is still inside the file. A clean transmittal has to **delete** excluded worksets with `WorksetTable.DeleteWorkset` (Revit 2022+). |
| Worksets can be listed without opening the model | `WorksharingUtils.GetUserWorksetInfo(ModelPath)` lists them in the dialog, and also **checks the output file** after export. |
| Revit 2024 added a purge API | `Document.GetUnusedElements(categories)` was added in 2024. Purging needs no add-ins or workarounds, and 2024 is our minimum version anyway. |
| Link paths can be rewritten in a closed file | `TransmissionData` (the API behind eTransmit) points each link at a new location and marks the file as transmitted. |
| Cloud models are identified by GUIDs, not file paths | `ModelPathUtils.ConvertCloudGUIDsToCloudPath(region, projectGuid, modelGuid)`. Closed-model mode needs a way to find those GUIDs (see Decision 4). |
| Unsynced work only exists in the user's local file | Live mode must transmit from the **local file**, not from central. |
| Shared deployment | Install from one place, update centrally, and keep each person's settings separate. |
| pyRevit engines | IronPython 2.7 is the most stable engine for WPF forms on 2024–2026. |

---

## Decision

### 1. One button, a start page, one shared export process

The ribbon has one large **Handover** button on a panel labelled **Transmittal**. Clicking it opens a start page with three cards:
- **The model that's open**: greyed out on the Home screen, or when a family is open.
- **A model on a drive**
- **A cloud model (ACC / BIM 360)**

Every choice produces the same `SourceModel`, which feeds the same dialog and export process. (Rev 3: this replaces the automatic mode detection, so users always see where the model comes from.)

```
 Start page ─┬─ open model ──► from_live   (local-file snapshot, includes unsynced work) ─┐
             ├─ on a drive ──► from_file                                                    ├─► TransmittalDialog ─► TransmittalJob ─► exporter
             └─ cloud ───────► from_cloud  (CollaborationCache list)                       ─┘
```

### 2. How the export works

1. **Open** a detached copy of the source in the background (`DetachAndPreserveWorksets`).
   - *Fast method:* open with the excluded worksets **closed**, so they are never loaded (see Decision 6).
2. **Delete the excluded worksets** in one transaction, using `DeleteWorkset` with `DeleteAllElements`.
3. **Optional cleanup** (checkboxes in the dialog, all off by default; the default is a worksets-only transmittal):
   - **Delete views not on sheets.** Keeps sheets, every view, schedule and legend placed on a sheet, and view templates. Option: also keep 3D views. If the starting view is deleted, it is reset to a sheet.
   - **Purge unused** with `GetUnusedElements`, repeated until nothing is left to purge (at most 5 passes). Purge runs **after** the view deletion, so elements that only those views used are removed too.
4. **Name** the file with the ISO 19650 naming rule (Decision 3).
5. **SaveAs** a new central model (`SaveAsCentral = True`, `Compact = True`, `MaximumBackups = 1`), then close it.
6. **Bundle the links** (Decision 5).
7. **Check the output**: run `GetUserWorksetInfo` on the output file. If any excluded workset is still listed, the job fails, and the fast method falls back to the slow one (Decision 6).
8. **Clean up** the `_backup` folder, then write a transmittal log (CSV) next to the output file.

### 3. ISO 19650 file naming from model parameters

The file name is built from a **pattern**, with a hyphen between fields, as ISO 19650 requires:

```
<ProjectNumber>-<Originator>[-<ProjectName>]-<YYYYMMDD>.rvt
e.g. 24017-BDA-RiversideHousing-20261124.rvt
```

| Field | Source (default) | If the value is missing |
|---|---|---|
| ProjectNumber | `ProjectInfo.Number` | Dialog flags it in red; the user must type a value |
| Originator | `ProjectInfo.OrganizationName`, or a configurable shared parameter on Project Information | Same as above |
| ProjectName | `ProjectInfo.Name` | **Left out**, along with its separator ("if it applies") |
| Date | Export date, `YYYYMMDD` | n/a |

- Each field's value is cleaned: spaces and characters that aren't allowed in file names or ISO fields are removed. Only `A–Z a–z 0–9` are kept inside a field, because the hyphen is reserved as the separator.
- Which parameter each field uses can be changed per person, or per office through a shared `naming.json` in the extension. That lets offices that use a different Originator parameter set their own mapping.
- **Live mode:** the dialog shows the actual file name before export, and you can edit it.
  **Closed mode:** the parameters can't be read until the model opens. The dialog shows the pattern (`{Number}-{Originator}-{Name}-20261124`), and the exporter fills it in after opening. If a required value is missing, the job stops before saving and tells you which parameter to fix.

### 4. Cloud models (ACC / BIM 360) in both modes

- **Live mode:** `doc.IsModelInCloud` → read the cloud path with `doc.GetCloudModelPath()`. Unsynced work comes from the local cache copy (Decision 7).
- **Closed mode:** the file browser has a second tab, **"Cloud models"**, listing models found in Revit's **CollaborationCache** folder:
  `%LOCALAPPDATA%\Autodesk\Revit\Autodesk Revit 20XX\CollaborationCache\<account>\<projectGuid>\<modelGuid>.rvt`
  That folder already holds the project and model GUIDs needed to build the cloud path. This covers every cloud model the user has opened on that PC before, which is the normal case for people issuing transmittals.
  - *Not in the MVP:* browsing ACC models you've never opened. That needs APS (Autodesk Platform Services) sign-in and the Data Management API. Until then, the cloud tab says "Open the model once in Revit to make it appear here."
  - The cloud region (US / EMEA / AUS) is detected from the cache folder, or set once in settings.
- Opening a cloud model detached is read-only for the cloud. The output is always a **local .rvt**.

### 5. Bundling linked models (like eTransmit)

Output folder layout:

```
<Output>\<IsoName>\
    <IsoName>.rvt
    Links\
        <linked models as-is, or detached copies>.rvt
        <CAD / IFC / image links>
    Transmittal_<IsoName>.csv
```

- **After** the workset deletion and cleanup, collect the external references (Revit links and CAD links) that **still have an instance** in the cleaned model. A link that only existed on a removed workset is left out automatically. Image links are not bundled in the MVP.
- **Linked .rvt files** are copied as detached files (open detached → SaveAs, with no workset filtering) so they also have no connection to their central. Cloud-hosted links are opened by cloud path and saved locally.
  **CAD and image links** are plain file copies.
- After the main file is saved and closed, use `TransmissionData.ReadTransmissionData` to repoint each reference to `Links\<file>` (a relative path), set `IsTransmitted = True`, and save with `WriteTransmissionData`.
- Links that can't be reached (missing file, no access to the cloud project) are **logged as warnings**. They don't stop the transmittal.
- Nested links (links inside links) are left as is in the MVP and logged.

### 6. Faster export of large models, with automatic fallback

| Method | How | When |
|---|---|---|
| **Fast** (default) | Open with `WorksetConfiguration(CloseAllWorksets).Open(keptIds)`, then delete the excluded (closed) worksets | Always tried first |
| **Safe** | Open with all worksets loaded, then delete | Used automatically if the fast method fails or the output check finds an excluded workset still there |

The output check (export step 7) is what makes the fast method safe to ship. It's a cheap check that reads the saved file without opening it. If the fast method ever leaves something behind, the safe method runs and the log says why. The spike (Action 1) decides whether the fast method can ever be trusted on its own.

### 7. Live mode includes your unsynced work

Unsynced changes are in the user's **local file** (or, for cloud models, the local cache copy), not in central. So:

1. If the open model has **unsaved** changes, ask: **"Save your local copy first? (This does NOT sync to central.)"** → `doc.Save()` saves only your local file. If you say no, the transmittal includes everything up to your last save.
2. **Copy** the local file (`doc.PathName`, or the cache file for cloud models) to a temporary folder. This is the snapshot.
3. Run the export on that snapshot (opened detached). The live session, the local file and central are not changed. The only exception is the optional save in step 1.
4. Delete the snapshot afterwards.

Standalone (non-workshared) models: same flow, but the copy is opened normally, since there is nothing to detach from.

---

## Options Considered

### A. Detach → Delete worksets → SaveAs (chosen)
Truly clean output. Central is only read. Same process for both modes. Downside: deleting a workset can remove hosted elements on kept worksets (see Trade-off 3).

### B. Open with excluded worksets closed → SaveAs (rejected as the final result)
Fast, but the closed worksets are still in the file. It's kept only as **the opening step** of the fast method, always followed by deletion and the output check.

### C. eTransmit / external batch (Revit Batch Processor, APS Design Automation) (rejected)
eTransmit can't filter worksets. External batch tools are too heavy for a one-click shared tool. We borrow eTransmit's **API** (`TransmissionData`) for link handling instead.

### Cloud model discovery in closed mode
| Option | Effort | Coverage | Decision |
|---|---|---|---|
| CollaborationCache scan | Low | Models opened on this PC before | **MVP** |
| APS sign-in + Data Management API | High (app registration, token storage) | Every model the user can access | Phase 2 |
| Paste an ACC model URL / GUIDs | Low | Anything, but fiddly | Hidden "Advanced" fallback |

### Live mode source
| Option | Unsynced work? | Risk | Decision |
|---|---|---|---|
| Open from central | No | Lowest | Rejected (you asked for unsynced work) |
| **Snapshot of the local file** | Yes (saved work) | Low (copy of a file Revit has open, checked in the spike) | **Chosen** |
| `SaveAs` of the live doc | Yes | **Changes the live session**: the open doc becomes the copy | Rejected |

### Python engine
**IronPython 2.7.** Keep the core code free of 2.7-only syntax so it can move to CPython 3 later.

---

## Trade-off Analysis

1. **Speed vs certainty.** The fast method is the default, the safe method is the fallback, and the output check decides between them. You get the speed on most models without ever sending a model that still has excluded content.
2. **Unsynced work vs not touching the live session.** Including unsynced work needs a save of your local file (not a sync). That's the one point where the tool affects your session, so it always asks first.
3. **Hosted-element cascade.** Deleting a workset can delete hosted elements on kept worksets (e.g. doors in walls on a removed workset). The dialog warns about this, and the log records element counts per category before and after.
4. **Deleting views vs keeping work.** "Views not on sheets" can remove working views the recipient might want. It's off by default, view templates are always kept, and there's an option to keep 3D views.
5. **Closed-mode naming.** Parameters can't be read before opening, so the final name is only known during export. The trade-off: a fast dialog with a pattern preview, instead of a slow dialog with the actual name.
6. **Bundling links costs time and disk space.** Each linked .rvt is opened and saved. The dialog shows the number of links and has an "Include linked models" checkbox (on by default).

---

## Consequences

**Easier**
- One button produces an ISO-named, clean, self-contained transmittal folder with its links and a log.
- Your unsynced work can be issued without syncing first.
- Cloud and file-server models behave the same.

**Harder**
- More moving parts (links, cloud, snapshots). Testing across versions matters more.
- The CollaborationCache folder layout isn't an official API, and Autodesk could change it. Wrap it in one module (`cloud.py`) so that's the only place to fix.
- Exporting links makes jobs longer. A progress bar and a cancel button are required.

**Revisit later**
- APS sign-in for browsing any cloud model.
- Batch mode (several models, one preset) and saved presets.
- Workset filtering for linked models.
- Nested links.

---

## Proposed Extension Layout

```
Handover.extension/
├── Handover.tab/Transmittal.panel/Handover.pushbutton/
│   ├── script.py          # detect mode → source → dialog → exporter
│   ├── icon.png
│   └── bundle.yaml
├── config/
│   └── naming.json        # office default ISO pattern + parameter mapping
└── lib/transmittal/
    ├── sources.py         # ClosedModelSource, LiveModelSource (snapshot)
    ├── cloud.py           # CollaborationCache scan, cloud ModelPath building
    ├── worksets.py        # read worksets, fast/safe deletion
    ├── cleanup.py         # delete views not on sheets, purge loop
    ├── naming.py          # ISO name from ProjectInfo + config, sanitising
    ├── links.py           # collect, copy/detach, TransmissionData repath
    ├── exporter.py        # the export steps, output check, fallback
    ├── dialog.py + .xaml  # WPF UI
    ├── log.py             # CSV transmittal record
    └── compat.py          # Revit version guards
```

**Sharing:** host the extension in a Git repo. Each person installs it with `pyrevit extend ui Handover <git-url>` and gets updates from pyRevit's **Update** button. Personal settings use `script.get_config()`, and office defaults are in `config/naming.json`.

---

## Action Items

1. [ ] **Spike (1 day), run on Revit 2024 and the latest version:**
   - Fast method: `DeleteWorkset` on **closed** worksets in a detached doc → check the output with `GetUserWorksetInfo`.
   - Copying a local file while Revit has it open (file server and cloud cache).
   - The CollaborationCache folder layout on each version → build a cloud `ModelPath` and open it detached.
   - Use `TransmissionData` to repath links in the saved output.
   - `GetUnusedElements` purge loop on a real project.
   - Confirm the button can be clicked on the Home screen.
2. [ ] Scaffold the extension and set the IronPython engine.
3. [ ] `naming.py` + `naming.json` (ISO pattern, parameter mapping, sanitising).
4. [ ] `sources.py` + `cloud.py` (both modes → `SourceModel`).
5. [ ] `worksets.py` + `cleanup.py`.
6. [ ] `exporter.py`, including the output check and fallback; always close background docs in `finally`.
7. [ ] `links.py` (collect, copy, repath).
8. [ ] Dialog: output folder, name preview (editable in live mode), workset checklist, cleanup checkboxes, "Include linked models", hosted-element warning, progress and cancel.
9. [ ] Transmittal CSV log.
10. [ ] Test matrix:
    - Revit 2024 / 2025 / 2026 / latest
    - × standalone / file-server workshared / ACC cloud
    - × closed / live (with and without unsynced work)
    - × with and without links
    - × another user active in central
11. [ ] Pilot rollout, plus a one-page user guide.

### Still open
- **Originator source:** is it `Organization Name` on Project Information, or a shared parameter (what's its name)?
- **ISO fields:** should the name also carry the other ISO 19650 fields (Volume, Level, Type, Role, Number), or just the four fields above?
- **Bundled links:** should detached linked models keep their original file name, or be renamed with the same ISO pattern?
