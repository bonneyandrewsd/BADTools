# ADR-005: Changing the properties group of a loaded parameter

**Status:** Accepted
**Date:** 2026-11-25
**Deciders:** Owner

## Context
The properties group decides where a parameter appears in the Properties palette (Identity Data, Dimensions,
Data, ...). Until now Param only set it when a parameter was first loaded. Moving one afterwards meant
Manage > Project Parameters > Modify, one at a time, or editing each family.

## Decision
Allow it. Select loaded rows, pick a group in the right-hand panel, Apply, tick, Load.

- **Project:** `InternalDefinition.SetGroupTypeId()` (Revit 2022+). The group lives on the definition, not
  the binding, so no `ReInsert` is needed and every value is kept. Done in the same transaction as
  adding categories, so it's one Ctrl+Z.
- **Family editor:** the same call on `FamilyParameter.Definition`.
- **Add to Families: not changed.** Every row defaults to "Data" there (Param can't see each family's
  group without opening it), so moving groups would silently rehouse parameters the families already have.
- New status **"▲ Group to change"** (`GROUP_DIFFERS`). Instance/Type differs and categories to add win
  over it in the list; Load still moves the group in those cases.
- An unknown group label is ignored rather than defaulted, so a parameter is never moved by accident.

## Consequences
- Group is the one property of an existing parameter Param will change, because it's display only.
  Instance/Type and removing categories stay off limits (they lose values).
- Changing the group in a project doesn't change it inside families, and vice versa: Revit keeps them
  separately.
