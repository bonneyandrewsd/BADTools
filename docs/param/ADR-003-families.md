# ADR-003: Shared parameters in families

**Status:** Accepted
**Date:** 2026-11-24
**Deciders:** BIM lead (owner)
**Builds on:** ADR-001 (decisions Q6, Q15, Q16), ADR-002 (the window)

## Context
The owner wants two things:
1. **From a project:** add shared parameters to loadable families *without opening each family*.
2. **In the family editor:** use the same Shared Parameters window to add shared parameters to the open family.

Already decided (ADR-001): loadable families only, picked from a list; a family that already has a
*different* parameter with the same name is skipped and reported; the whole run is one Ctrl+Z; no backup
.rfa files; library files on the server are never touched.

## Decision

### Three modes, one window
The ADR-002 window gets a **mode**. The list, selection, ticking and the Instance/Type + properties group
panel work the same in all three; only the right-hand checklist and the Load action change.

| Mode | Opened by | Right-hand checklist | Statuses | Load does |
|---|---|---|---|---|
| **Project** | Shared Parameters, in a project | Categories | as ADR-002 | Bind to categories |
| **Family editor** | Shared Parameters, in a family | none (a family has one category) | In family / Not in family / Name clash / Instance-Type differs | `FamilyManager.AddParameter`, one transaction |
| **Add to Families** | new **Add to Families** button, in a project | Families in the project, grouped by category, with search and **"Tick families of selected elements"** | Ready | For each ticked family: edit, add, reload |

### Adding to families from the project (no family editor window)
```
TransactionGroup (project)  -> one Ctrl+Z for the whole run
  for each ticked family:
    famdoc = doc.EditFamily(family)          (opens in memory, no window)
    Transaction(famdoc): AddParameter for each ticked parameter
        - already has this GUID       -> "already had it"
        - same name, different param  -> "skipped: name clash"
    famdoc.LoadFamily(doc, KeepProjectValues)  (only if something was added)
    famdoc.Close(False)                       (always, in finally)
  Assimilate
```
- **KeepProjectValues** (`IFamilyLoadOptions`): reload with `overwriteParameterValues = False`, so type values
  people have changed in the project are kept. Nested shared families keep the project's version.
- Families that can't be edited are not listed: in-place families, and families where `IsEditable` is false
  (system families like walls aren't Family elements anyway).
- A cancellable progress bar. Cancel rolls back the whole group, so nothing changes.
- One failure (e.g. a family someone else owns in a workshared model) is reported and the run continues.

### What the list can't know up front
Revit can only tell whether a family has a parameter by opening it, which is too slow to do for every family
just to show a status. So the Add to Families list shows **Ready**, and the report afterwards says for each
family what was added, what it already had, and what was skipped.

## Options Considered

### Option A: one window with modes (chosen)
| Dimension | Assessment |
|-----------|------------|
| Complexity | Medium: one window class, three small mode objects |
| Cost | None |
| Scalability | ~1 s per family to edit and reload; 50 families ≈ 1 min, with a progress bar |
| Team familiarity | High: the same window everywhere |

**Pros:** one thing to learn and maintain. **Cons:** the window code has a few `if mode` branches.

### Option B: separate windows per job
**Pros:** each one is simpler. **Cons:** three copies of the list, selection and ticking code, which drift apart. **Rejected.**

### Option C: open every family to show the true status per family
**Pros:** exact status before loading. **Cons:** opening 200 families before the window even appears. **Rejected**; the report covers it.

## Consequences
- **Easier:** adding a parameter to 30 door families is one run. The same tool works inside the family editor.
- **Harder:** reloading families is slow and touches every edited family in the project (it's a real reload).
- **Revisit:** a "save these changed families back to the library" option, which is deliberately not done (ADR-001 Q16).

## Action Items
1. [x] `families.py`: list families, edit/add/reload, KeepProjectValues
2. [x] Window modes; Add to Families button; Shared Parameters allowed in the family editor
3. [ ] Owner tests: family editor, and Add to Families on a few door families, in Revit 2024/2025/2026
