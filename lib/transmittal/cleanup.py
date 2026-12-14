# -*- coding: utf-8 -*-
"""Optional cleanup: remove links and imports, delete views not on sheets, purge unused elements."""
from System.Collections.Generic import HashSet, List
from Autodesk.Revit.DB import (
    CADLinkType,
    ElementId,
    FilteredElementCollector,
    ImportInstance,
    RevitLinkType,
    ScheduleSheetInstance,
    StartingViewSettings,
    View,
    ViewSchedule,
    ViewSheet,
    ViewType,
)
# Panel schedules live in the Electrical sub-namespace, not Autodesk.Revit.DB itself.
from Autodesk.Revit.DB.Electrical import PanelScheduleSheetInstance

try:
    from Autodesk.Revit.DB import PointCloudType
except ImportError:  # guard: a missing class must never stop the whole button loading
    PointCloudType = None

from transmittal import txn
from bonneytools.compat import id_value


def remove_links_and_imports(doc):
    """Remove every Revit link (incl. IFC), CAD link, CAD import and point cloud.

    For transmittals to consultants, who add their own links. Returns
    (links_removed, imports_removed).
    """
    def ids_of(cls):
        return [e.Id for e in FilteredElementCollector(doc).OfClass(cls)] if cls else []

    # Imported (not linked) CAD exists only as instances; linked CAD and Revit links
    # are removed through their type, which also removes every placed instance.
    imports = [e.Id for e in FilteredElementCollector(doc).OfClass(ImportInstance) if not e.IsLinked]
    link_types = ids_of(RevitLinkType) + ids_of(CADLinkType) + ids_of(PointCloudType)
    if not imports and not link_types:
        return 0, 0

    def work():
        removed_imports = _delete_ids(doc, imports) if imports else 0
        removed_links = _delete_ids(doc, link_types) if link_types else 0
        return removed_links, removed_imports

    return txn.run(doc, "Remove links and imports", work)

# View types that are never "working views": leave them alone.
_NEVER_DELETE = set([
    ViewType.ProjectBrowser,
    ViewType.SystemBrowser,
    ViewType.Internal,
    ViewType.Undefined,
    ViewType.DrawingSheet,
])


def _views_on_sheets(doc):
    placed = set()
    for sheet in FilteredElementCollector(doc).OfClass(ViewSheet):
        for vid in sheet.GetAllPlacedViews():  # plans, sections, legends, drafting...
            placed.add(id_value(vid))
    for ssi in FilteredElementCollector(doc).OfClass(ScheduleSheetInstance):
        placed.add(id_value(ssi.ScheduleId))
    for psi in FilteredElementCollector(doc).OfClass(PanelScheduleSheetInstance):
        placed.add(id_value(psi.ScheduleId))
    return placed


def delete_views_not_on_sheets(doc, keep_3d=False):
    """Delete every view that isn't on a sheet. Returns how many were deleted.

    Always kept: sheets, view templates, revision schedules on title blocks,
    and the parent of any dependent view that is on a sheet (deleting a
    parent view deletes its dependents too).
    """
    placed = _views_on_sheets(doc)
    views = list(FilteredElementCollector(doc).OfClass(View))

    keep = set(placed)
    for v in views:
        if id_value(v.Id) in placed:
            parent = v.GetPrimaryViewId()
            if parent != ElementId.InvalidElementId:
                keep.add(id_value(parent))

    doomed = []
    for v in views:
        if v.IsTemplate or isinstance(v, ViewSheet) or v.ViewType in _NEVER_DELETE:
            continue
        if keep_3d and v.ViewType == ViewType.ThreeD:
            continue
        if isinstance(v, ViewSchedule) and v.IsTitleblockRevisionSchedule:
            continue
        if id_value(v.Id) in keep:
            continue
        doomed.append(v.Id)

    if not doomed:
        return 0

    def work():
        # If the starting view is about to go, point it at a sheet first.
        settings = StartingViewSettings.GetStartingViewSettings(doc)
        doomed_ints = set(id_value(i) for i in doomed)
        if id_value(settings.ViewId) in doomed_ints:
            sheets = list(FilteredElementCollector(doc).OfClass(ViewSheet))
            settings.ViewId = sheets[0].Id if sheets else ElementId.InvalidElementId
        return _delete_ids(doc, doomed)

    return txn.run(doc, "Delete views not on sheets", work)


def purge_unused(doc, max_passes=5):
    """Purge unused elements with the Revit 2024+ API, repeating until nothing is left.

    One pass can make more things unused (e.g. a purged type frees its
    material), which is why it repeats. Returns the total number purged.
    """
    total = 0
    for _ in range(max_passes):
        unused = doc.GetUnusedElements(HashSet[ElementId]())  # empty set = all categories
        if unused.Count == 0:
            break
        removed = txn.run(doc, "Purge unused", lambda: _delete_ids(doc, list(unused)))
        total += removed
        if removed == 0:
            break
    return total


def delete_counted(doc, name, elements):
    """Delete elements in one transaction. Returns (removed, refused) as {category name: count},
    checked after the commit, because Revit can refuse or undo a deletion without an exception."""
    found = [(el.Id, el.Category.Name if el.Category is not None else "Other") for el in elements]
    if found:
        txn.run(doc, name, lambda: _delete_ids(doc, [eid for eid, _ in found]))
    removed, refused = {}, {}
    for eid, cat in found:
        counts = removed if doc.GetElement(eid) is None else refused
        counts[cat] = counts.get(cat, 0) + 1
    return removed, refused


def _delete_ids(doc, ids):
    """Delete ids in one call. If that fails, delete one by one and skip the ones Revit refuses."""
    try:
        doc.Delete(List[ElementId](ids))
        return len(ids)
    except Exception:
        count = 0
        for eid in ids:
            try:
                if doc.GetElement(eid) is not None:
                    doc.Delete(eid)
                    count += 1
            except Exception:
                pass
        return count
