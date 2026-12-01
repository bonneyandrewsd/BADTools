# -*- coding: utf-8 -*-
"""Read, open and delete user worksets."""
from System.Collections.Generic import List
from Autodesk.Revit.DB import (
    DeleteWorksetOption,
    DeleteWorksetSettings,
    FilteredWorksetCollector,
    WorksetConfiguration,
    WorksetConfigurationOption,
    WorksetId,
    WorksetKind,
    WorksetTable,
    WorksharingUtils,
)

from transmittal import TransmittalError, txn


class WorksetInfo(object):
    """A user workset, as shown in the dialog. Works for open and closed models alike."""

    def __init__(self, id_int, name, is_default=False):
        self.id = id_int
        self.name = name
        self.is_default = is_default

    def __repr__(self):
        return "<Workset {} '{}'>".format(self.id, self.name)


def _sorted(items):
    return sorted(items, key=lambda w: w.name.lower())


def from_file(model_path):
    """List user worksets straight from the file, without opening it."""
    previews = WorksharingUtils.GetUserWorksetInfo(model_path)
    return _sorted(
        WorksetInfo(p.Id.IntegerValue, p.Name, p.IsDefaultWorkset) for p in previews
    )


def from_document(doc):
    if not doc.IsWorkshared:
        return []
    collector = FilteredWorksetCollector(doc).OfKind(WorksetKind.UserWorkset)
    return _sorted(
        WorksetInfo(w.Id.IntegerValue, w.Name, w.IsDefaultWorkset) for w in collector
    )


def open_config(keep_ids):
    """WorksetConfiguration that opens only the given workset ids."""
    config = WorksetConfiguration(WorksetConfigurationOption.CloseAllWorksets)
    config.Open(List[WorksetId]([WorksetId(i) for i in keep_ids]))
    return config


def _delete_settings():
    return DeleteWorksetSettings(DeleteWorksetOption.DeleteAllElements, WorksetId.InvalidWorksetId)


def delete(doc, exclude_ids):
    """Delete the excluded worksets and every element on them.

    Returns (deleted_names, failed_names). Elements hosted by deleted
    elements go too, even if they sit on a kept workset.
    """
    excluded = set(exclude_ids)
    all_ws = list(FilteredWorksetCollector(doc).OfKind(WorksetKind.UserWorkset))
    kept = [w for w in all_ws if w.Id.IntegerValue not in excluded]
    targets = [w for w in all_ws if w.Id.IntegerValue in excluded]
    if not kept:
        raise TransmittalError("Keep at least one workset.")

    # Revit won't delete the active workset, so move "active" to a kept one first.
    table = doc.GetWorksetTable()
    if table.GetActiveWorksetId().IntegerValue in excluded:
        txn.run_either_way(doc, "Set active workset", lambda: table.SetActiveWorksetId(kept[0].Id))

    settings = _delete_settings()
    deleted, failed = [], []
    for ws in targets:
        if not WorksetTable.CanDeleteWorkset(doc, ws.Id, settings):
            failed.append(ws.Name)
            continue
        ws_id = ws.Id
        txn.run_either_way(
            doc, "Delete workset", lambda: WorksetTable.DeleteWorkset(doc, ws_id, settings)
        )
        deleted.append(ws.Name)
    return deleted, failed


def remaining_in_file(model_path, excluded_names):
    """Output check: which excluded worksets are still in the saved file? Should be none."""
    present = set(p.Name for p in WorksharingUtils.GetUserWorksetInfo(model_path))
    return sorted(n for n in excluded_names if n in present)
