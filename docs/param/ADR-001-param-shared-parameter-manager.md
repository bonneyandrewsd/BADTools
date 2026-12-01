# ADR-001: Param, a pyRevit shared parameter manager

**Status:** Accepted, but sections 3–4 (the map, guessing, write-back) are superseded by `ADR-002-user-picks-categories.md`
**Date:** 2026-11-24
**Deciders:** BIM lead (owner)
**Supersedes:** `Dynamo/SharedParameters/docs/ADR-001-shared-parameter-loader.md`

## Context
The office needs to get shared parameters into Revit projects consistently:
- **New project:** load the office set, each parameter on the right categories.
- **Running project:** find the parameters added to the shared parameter file since setup, and load only those.
- **Families:** add shared parameters to loadable families in the project without opening each family.

A first attempt used two Dynamo scripts. They run blind: you press Run and read a report. They can't
show what's loaded, let you pick several parameters, or edit families. The owner wants a window.

What we know about the environment (found 2026-11-24):
- The office file is the office shared parameter file (`Office_Shared_Parameters.txt`): **153 parameters in 10 groups**.
- The groups are by **topic, not category** (01 Project and drawing information … 06 Performance …
  10 Handover). A group name doesn't say which category a parameter belongs on.
- Revit stores the shared parameter file path **per user, per Revit version** (`Revit.ini`
  `[Directories] ExternalParameters=`). A project does not remember its file. It only stores each
  parameter's name and GUID. On the owner's PC, Revit 2024 has a path set; 2025 and 2026 have none.
- The same conventions as Handover apply: Revit 2024+, pyRevit 6 (IronPython 3.4) and older pyRevit
  (IronPython 2.7), no f-strings, `.format()`, `io.open`, and a `compat.id_value()` style for ElementIds.

## Decision

### 1. A separate pyRevit extension named **Param**
- Folder `Param.extension`, ribbon tab **Param**, own GitHub repo, `dev` → `main` branches like Handover.
- It stays **separate from Handover** (owner's choice). The two share conventions, not code.
- Version 1: **Shared Parameters** button. Version 2: **Add to Families** button.
- The Dynamo scripts are deleted once the version 1 button works.

### 2. The shared parameter file: whatever Revit has set
- The window opens the file in Revit's setting (Manage ▸ Shared Parameters) and shows its path at the
  top, with **Browse** to switch. If none is set (as in 2025/2026 today), it asks you to pick one.
- The file is opened read-only and Revit's setting is put back exactly as it was afterwards.

### 3. The destination document (the "map") is the source of truth
- A CSV that opens in Excel, **one row per parameter**:
  `Parameter Name | GUID | Categories | Instance/Type | Properties Group | SP Group | Notes`
  (SP Group is only for sorting and reading in Excel; Param ignores it.)
- `Instance/Type` may also be **Skip**: the parameter is deliberately never loaded and is never flagged as
  needing a decision (e.g. the Installation Gap parameters, which the office doesn't use).
- Office rule for doors and windows (owner, 2026-11-24): *if something changes on the component, it is a
  different type*. So door/window parameters are Type, except those describing where a placed item is or how
  it's flipped (Asset ID, Location, Door Location/Orientation, Glazing Direction, Handing, Opening Angle,
  Coordination Status), and those shared with Rooms (Access Clear Height/Width).
- Rows are matched by **GUID**, so renaming a parameter doesn't break its row. Categories are
  `;`-separated display names (`Doors;Walls;Floors`).
- **It is saved in the plugin folder**: `Param.extension/config/maps/<shared parameter file name>_map.csv`
  (e.g. `Office_Shared_Parameters_map.csv`). Each shared parameter file gets its own map,
  found by name.
- **First version:** Claude writes it once from R10, judging each parameter by its name, group and
  description. The owner reviews it in Excel before it's committed.

### 4. "Smart learning" means guess, confirm, then write back. No live AI.
When a parameter isn't in the map yet, Param guesses its destination, in this order:
1. **Families in the project that already contain the GUID.** Their categories and instance/type win.
2. **Words in the parameter's name or description** matched to Revit category names (e.g. "Room", "Door").
3. **Nothing found.** The categories are left blank and the row is flagged; Load is disabled for it until you pick.

Guesses are shown already ticked, with their source ("from 3 door families"). When you load, your
confirmed answers are **written back into the map**, so that parameter is never asked about again.

### 5. One window, one list, with a status per parameter
| Status | Meaning |
|---|---|
| ✅ Loaded | Bound in the project on all its mapped categories |
| ➕ Not loaded | Ticking it loads it |
| ⚠️ Categories missing | Bound, but the map lists categories it's not on yet |
| ❗ Name clash | The project has a *different* parameter (other GUID) with this name |
| ❓ Not in this file | Bound in the project, but its GUID isn't in the chosen file (wrong file, or a duplicate) |

Rows are grouped by the file's groups, with search, a **"show only not loaded"** filter, select-all and
**Load**. All the selected rows go in as one undoable transaction. This one window replaces both Dynamo scripts.

### 6. Safety rules (carried over from the Dynamo design)
- Match by GUID, never by name.
- Never switch an existing binding between Instance and Type, because that loses values. Flag it instead.
- Adding categories to an existing binding is allowed (`ReInsert`). Removing them is not done by the tool.
- Use `GroupTypeId` / `ForgeTypeId`, not `BuiltInParameterGroup` (removed in Revit 2025).

### 7. Version 2: Add to Families
- You pick shared parameters (rows from the same list) and **loadable families** from a list filtered by category.
- For each family: `doc.EditFamily` (in the background, with no editor window) → `FamilyManager.AddParameter`
  (instance/type from the map) → `LoadFamily` back, overwriting the family **in the project only**. Library `.rfa`
  files on the server are never touched.
- A family that already has a **different parameter with the same name** is skipped and reported, never replaced.
- The whole run is **one undoable action** (Ctrl+Z). No backup `.rfa` copies.
- System families (walls, floors, roofs…) are out of scope. The project binding from version 1 covers them.

## Options Considered

### Option A: pyRevit extension with a window (chosen)
| Dimension | Assessment |
|-----------|------------|
| Complexity | Medium: a window (XAML), a list, a CSV map, Revit bindings, and family editing in v2 |
| Cost | None. pyRevit is already installed for Handover |
| Scalability | Handles 153+ parameters and many projects; the map grows with use |
| Team familiarity | High for users (a ribbon button and a tick list); the codebase follows Handover's patterns |

**Pros:** you see the state before acting, can pick several at once, can edit families, and it learns.
**Cons:** more code to maintain than a Dynamo graph; needs pyRevit on every machine.

### Option B: the two Dynamo scripts (previous ADR)
| Dimension | Assessment |
|-----------|------------|
| Complexity | Low |
| Cost | None |
| Scalability | Fine for loading; can't edit families sensibly |
| Team familiarity | Medium: Dynamo Player is familiar, but the report-only workflow isn't |

**Pros:** no install beyond Revit. **Cons:** runs blind, no picking, no families, no learning.

### Option C: one combined extension with Handover
**Pros:** one install, one repo. **Cons:** the owner wants them separate. Releasing one shouldn't risk the
other, and some users may only need one. **Rejected by the owner.**

### Option D: live AI inside the plugin to guess categories
**Pros:** better guesses for unusual names. **Cons:** needs internet, an API key and a running cost on every
machine, and sends parameter names outside the office. A one-off AI pass to write the first map gets most
of the benefit. **Rejected.**

## Trade-off Analysis
The main trade-off is **map location**. The owner chose the plugin folder, so the map ships and versions
with Param, and every user gets the same destinations from one GitHub release. The cost: the "learning"
write-back changes a file inside a git-managed folder on each user's PC. If pyRevit updates the extension
with `git pull`, a locally changed map may block the update or be overwritten. **The rollout method
(still to be decided) has to resolve this.** Possible answers:
- learned answers go to a separate per-user `learned.csv` (not in git), merged over the shipped map, and
  the BIM lead periodically copies good ones into the shipped map; or
- only the BIM lead's machine writes back, and other users' confirmations apply to that session only.

Guessing order: families first, because a family that already carries the GUID is hard evidence;
name words second; never the topic-based group names, which carry no category information.

## Consequences
- **Easier:** new-project setup is one window and one click. "What's new in the file?" is a filter.
  Families get parameters without opening the family editor.
- **Harder:** two files to keep in step (shared parameter file and map). A new shared parameter file
  release (R11…) needs its own map, though rows carry over by GUID, so only new parameters need checking.
- **Revisit:** the rollout method (see above). Whether R10 leaves "WIP". And Autodesk's cloud Parameter
  Service if the office moves to it.

## Layout (proposed)
```
Param.extension/
  Param.tab/Parameters.panel/
    SharedParameters.pushbutton/   script.py, bundle.yaml, icon   (v1)
    AddToFamilies.pushbutton/                                     (v2)
  lib/param/
    spfile.py      open the shared parameter file, restore Revit's setting
    mapdoc.py      read/write the map CSV (GUID-keyed)
    status.py      compare file vs project → one status per parameter
    guess.py       families → name words → blank
    binder.py      Insert / ReInsert bindings in one transaction
    families.py    v2: EditFamily → AddParameter → LoadFamily
    dialog.py + ParamWindow.xaml
    compat.py, txn.py   (same ideas as Handover's)
  config/maps/Office_Shared_Parameters_map.csv
  docs/ADR-001-param-shared-parameter-manager.md
```

## Action Items
1. [ ] Write the first map from R10 (153 rows); the owner reviews it in Excel
2. [ ] Scaffold `Param.extension` (tab, panel, button, lib, config) and set up git
3. [ ] Build v1: window, status list, filter, multi-select Load, write-back
4. [ ] Test v1 in Revit 2024, 2025 and 2026 on a new project and a running project
5. [ ] Delete `Dynamo/SharedParameters` once v1 works
6. [ ] Decide the rollout method, including how learned answers reach the shipped map
7. [ ] Build v2: Add to Families (skip name clashes, one undoable action)
8. [ ] Decide where **ABC-HP Control Export** goes (left blank in the R10 map)
9. [ ] Shared parameter file R11, requested 2026-11-24: add **Bay Number** and **EV Charging (Yes/No)** for the
       Parking category, then add their rows to the map

## Map review log
2026-11-24, owner and Claude reviewed the R10 map category by category: Doors (64), Windows (49),
Walls (29), Floors (25), Roofs (20), Ceilings (18), Furniture (13), Parking (14). Decisions:
- Doors and windows follow the "different component = different type" rule. All hardware, fire, self-closing,
  undercut and access control parameters are Type; Handing and Opening Angle stay Instance.
- Skip: Installation Gap (×4), Wall 1–4 Finish, Wall Finish Description, Floor Finish Description.
- Acoustic DnT,w+Ctr and LnT,w are Type.
- Location, Asset ID, Fire Compartment ID and Coordination Status go on Walls, Floors, Roofs and Ceilings (Instance).
- Asset ID also goes on Furniture, Generic Models and Parking. Detail Reference goes on Furniture. Acoustic Rw/Rw+Ctr go on Roofs.
- Parking gets location/zone/allocation/accessibility/usage, classification, NBS and Help.
- Not yet reviewed: Rooms, Areas, Sheets, Project Information, Casework, Curtain Panels, Railings, Stairs,
  equipment and MEP categories, Planting, Generic Models.
