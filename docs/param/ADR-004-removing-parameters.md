# ADR-004: Removing shared parameters

**Status:** Accepted
**Date:** 2026-11-24
**Deciders:** BIM lead (owner)
**Builds on:** ADR-002 (the window), ADR-003 (families, three modes)

## Context
The owner wants to remove shared parameters as well as add them: from the project, from the open family
(family editor), and from families loaded in a project without opening them.

Removing is the dangerous direction. The values typed into the parameter are deleted, and schedules,
tags, filters and formulas that use it lose it. ADR-001's rule "never remove" applied to *loading*.
Removal is now a separate action that you choose on purpose, with a warning first.

## Decision

### One window, a second button
A **Remove ticked** button sits next to Load in all three modes.

| Mode | What Remove does | Revit call | Undo |
|---|---|---|---|
| Project | Deletes the project parameter (as Manage ▸ Project Parameters ▸ Delete) | `BindingMap.Remove(definition)` | one Ctrl+Z |
| Family editor | Deletes the parameter from this family | `FamilyManager.RemoveParameter` | one Ctrl+Z |
| Families (from a project) | For each ticked family: open in memory, delete, reload, close | `EditFamily` → `RemoveParameter` → `LoadFamily(KeepProjectValues)` | one Ctrl+Z (TransactionGroup) |

### Ticking rules
- Rows that are **in** the project or family (Loaded, Categories to add, Instance/Type differs) can now be
  ticked, for removal. Before, they couldn't be ticked at all.
- **Load** acts only on ticked rows that can be loaded. **Remove** acts only on ticked rows that are in the
  project/family. Each button is enabled only when it has something to act on.
- In the families mode every row is "Ready". Remove deletes the ticked parameters from the ticked families
  that have them, and reports "wasn't there" for the rest.

### Safety
- **Project:** before asking, Param counts how many elements and types **have a value** in each parameter
  being removed. The question shows that number ("ABC-Fire Resistance: 214 values will be lost").
- **All modes:** a Yes/No question that says values, schedule fields, tags and filters using the parameter
  are lost, and that it's one Ctrl+Z.
- Removing a project parameter doesn't remove the same shared parameter from families that contain it.
  Their own copy stays, which is Revit's behaviour. The confirm message says so.
- A family parameter that Revit refuses to delete (e.g. it's used in a formula, or locked by a label) is
  reported, and the rest carry on.
- Removing only *some categories* from a project parameter is **not** in scope. Loading still only adds categories.

## Options Considered

### Option A: Remove button in the existing window (chosen)
| Dimension | Assessment |
|-----------|------------|
| Complexity | Low: reuses selection, ticking, modes, the progress bar and the report |
| Cost | None |
| Scalability | Families: ~1 s each, as for adding |
| Team familiarity | High: same window, same ticks |

**Pros:** one tool for add and remove; the status column already shows what can be removed.
**Cons:** a destructive button next to a constructive one, which is mitigated by the value count and confirm.

### Option B: a separate "Remove Parameters" button and window
**Pros:** harder to remove by accident. **Cons:** duplicate window code; users would have to tick the same
parameters again in another window. **Rejected.**

### Option C: delete the SharedParameterElement (purges it from families' data too)
**Pros:** a total clean-out. **Cons:** goes far beyond what Manage ▸ Project Parameters does, it's less predictable,
and it's harder to explain. **Rejected.**

## Consequences
- **Easier:** cleaning old or duplicate parameters out of projects and families in bulk.
- **Harder:** a wrong click can lose data, so the value count and Ctrl+Z are the safety net.
- **Revisit:** removing single categories from a project parameter; removing the red "not in this file"
  parameters (currently only listed).

## Action Items
1. [x] binder.remove + count_values; families remove (editor + from project)
2. [x] Remove button, ticking rules, confirm messages, reports
3. [ ] Owner tests in a copy of a project: remove a project parameter, undo; remove from a family; remove from several families
