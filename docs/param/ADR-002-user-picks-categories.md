# ADR-002: The user picks categories; no destination map

**Status:** Accepted
**Date:** 2026-11-24
**Deciders:** BIM lead (owner)
**Supersedes:** ADR-001 sections 3 (the map), 4 (guessing and write-back) and the map review log

## Context
After first use of v1, the owner asked for three changes:
1. **Multi-select.** Select parameters by clicking their names, using Ctrl and Shift like Windows Explorer,
   and then tick or untick them all at once, instead of clicking each tick box.
2. **No typing categories.** Typing `Doors;Windows` allows typos. Categories must be *picked* from a list.
3. **No destination map.** Many projects won't have one, and it adds a second file to look after.
   The person running Param decides which categories each parameter goes on.

## Decision

### The window
```
+-----------------------------------------------------------+---------------------------+
| Shared parameter file [path..........................] [Browse]                       |
| 153 in file: 40 loaded, 113 not loaded ...                                            |
| [search.................]  [ ] Only show not loaded                                    |
+-----------------------------------------------------------+---------------------------+
| [ ] Parameter          Status        Categories   Kind  Grp| SELECTED: 12 parameters   |
| 01 Project and drawing information                         | Categories  [search....]  |
| [x] ABC-Client Code    Loaded        Project Info Inst  ID | [x] Doors                 |
| [ ] ABC-Issue Date     Not loaded    -            Type  Dat| [x] Windows               |
|  ...  (click names; Ctrl/Shift to select several)          | [ ] Walls  ...            |
|                                                            | ( ) Instance  (o) Type    |
|                                                            | Properties group [v]      |
|                                                            | [Apply to selected]       |
+-----------------------------------------------------------+---------------------------+
| [Tick selected] [Untick all]   12 ticked                          [Close] [Load ticked]|
+---------------------------------------------------------------------------------------+
```
- The list is a WPF `ListBox` with `SelectionMode="Extended"`, which gives Ctrl-click and Shift-click
  selection for free. Each item is a row built in code (still no data binding to IronPython objects).
- **Ticking a box on a selected row ticks every selected row.** A "Tick selected" button does the same.
- **The panel on the right** edits every selected row at once:
  - **Categories:** a checklist of every category in the project that can take parameters, with a search box.
    Nothing is typed, so there are no typos.
  - **Instance / Type:** radio buttons. Type is refused for Rooms, Areas, Spaces, Sheets, Views and
    Project Information, which have no types.
  - **Properties group:** a drop-down of Revit's own group names.
  - **Apply to selected** sets these values on the selected rows. Rows show the result as read-only text.
- Parameters already in the project are pre-filled with what the project has. Param only **adds**
  categories to them and never removes any (same safety rule as ADR-001).

### Statuses
| Status | Tickable | Meaning |
|---|---|---|
| Not loaded | ✅ | Not in the project; categories chosen |
| Pick categories | ✅ | Not in the project; no categories yet. Load refuses until there are some |
| Categories to add | ✅ | In the project; you've picked extra categories |
| Loaded | — | In the project, nothing to change |
| Instance/Type differs | — | You picked the other kind; Param won't switch it |
| Name clash | — | A different parameter with this name is already in the project |

### Removed
`mapdoc.py`, `guess.py`, `config/maps/`, the "Open in Excel" button, the yellow guess highlight, write-back,
and the Skip option. There are no files besides the shared parameter file itself.

## Options Considered

### Option A: selection + side panel (chosen)
| Dimension | Assessment |
|-----------|------------|
| Complexity | Medium: one ListBox and one panel |
| Cost | None |
| Scalability | Handles 150+ parameters; setting 20 parameters to Doors+Windows is one Apply |
| Team familiarity | High: Ctrl/Shift selection works like Explorer and Excel |

**Pros:** no typing, bulk edits, one place to edit. **Cons:** values are edited away from the row they belong to.

### Option B: a drop-down checklist inside each row
**Pros:** edit in place. **Cons:** 150 drop-downs. Setting the same categories on 20 parameters means 20 edits, which is the
problem the owner wants gone. **Rejected.**

### Option C: keep the map as optional defaults
**Pros:** one-click office standard. **Cons:** the owner wants the person, not a file, to decide; one more file to maintain.
**Rejected.** It could come back later as "Save/Load a selection preset" if wanted.

## Consequences
- **Easier:** works on any project with no setup. Bulk category assignment. No typos.
- **Harder:** every new project needs the categories picked by hand. The office standard lives in people's heads.
  The R10 review decisions (ADR-001 log) are kept there as guidance only.
- **Revisit:** if consistency across projects suffers, add presets (Option C, done differently).

## Action Items
1. [x] Remove the map and guessing code
2. [x] ListBox with Extended selection; ticking applies to the selection
3. [x] Category/kind/group panel with Apply to selected
4. [ ] Owner tests in Revit 2024/2025/2026
