# -*- coding: utf-8 -*-
"""Sheets: list them with their current revision, read a closed model's sheets, remove sheets from the output copy.

Sheets are matched by sheet number (unique in a model), never by ElementId, because the
export works on other documents (a detached copy, then a reopened merged copy).
"""
from Autodesk.Revit.DB import BuiltInParameter, FilteredElementCollector, StartingViewSettings, ViewSheet

from transmittal import TransmittalError, naming, revit_io, txn


class SheetInfo(object):
    def __init__(self, number, name, revision):
        self.number = number
        self.name = name
        self.revision = revision  # current revision as shown in the title block, e.g. "P03"; "" if none

    @property
    def label(self):
        return u"{} – {}".format(self.number, self.name)


def _real_sheets(doc):
    # Placeholder sheets are drawing-list rows with no sheet behind them.
    return [s for s in FilteredElementCollector(doc).OfClass(ViewSheet) if not s.IsPlaceholder]


def list_sheets(doc):
    """Every sheet, sorted by number."""
    found = []
    for s in _real_sheets(doc):
        rev = s.get_Parameter(BuiltInParameter.SHEET_CURRENT_REVISION)
        found.append(SheetInfo(s.SheetNumber, s.Name, (rev.AsString() or "").strip() if rev else ""))
    return sorted(found, key=lambda i: i.number)


def read_closed(app, source):
    """Open a closed model in the background just long enough to read its sheets and Project Information.

    Detached, with user worksets closed (sheets and views always load), never saved.
    Returns (sheets, name_inputs).
    """
    try:
        with txn.QuietFailures(app):  # e.g. "Revit cannot import some of the geometry" while opening
            doc = revit_io.open_model(app, source.open_path, source.is_workshared,
                                      keep_ids=[] if source.is_workshared else None)
    except TransmittalError:
        raise
    except Exception as ex:
        raise TransmittalError("Couldn't open the model to read its sheets ({}).".format(ex))
    try:
        return list_sheets(doc), naming.read_inputs(doc)
    finally:
        revit_io.close_quietly(doc)


def remove(doc, numbers):
    """Delete the sheets with these numbers. Returns how many were deleted."""
    wanted = set(numbers)
    doomed = [s for s in _real_sheets(doc) if s.SheetNumber in wanted]
    if not doomed:
        return 0
    doomed_ids = set(s.Id for s in doomed)

    def work():
        # The view a model opens on can't be deleted: point it at a sheet that stays.
        settings = StartingViewSettings.GetStartingViewSettings(doc)
        if settings.ViewId in doomed_ids:
            keep = [s for s in _real_sheets(doc) if s.Id not in doomed_ids]
            if keep:
                settings.ViewId = keep[0].Id
        for s in doomed:
            doc.Delete(s.Id)
        return len(doomed)

    return txn.run(doc, "Remove sheets", work)
