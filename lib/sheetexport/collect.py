# -*- coding: utf-8 -*-
"""Read what can be exported from the open model: sheets, views, schedules, and the parameter values names use."""
import re

from Autodesk.Revit import DB

from bonneytools import compat
from sheetexport import names

SHEET, VIEW, SCHEDULE = "sheet", "view", "schedule"

# Views that can't be printed or exported as drawings (or have their own tab: sheets, schedules).
_NOT_DRAWINGS = set(getattr(DB.ViewType, n) for n in (
    "DrawingSheet", "Schedule", "ColumnSchedule", "PanelSchedule", "ProjectBrowser", "SystemBrowser",
    "Internal", "Undefined", "Report", "CostReport", "LoadsReport", "SystemsAnalysisReport")
    if hasattr(DB.ViewType, n))


class Item(object):
    """One row of a list. `cells` are the texts shown; `values` (parameter name -> text) feed the file name."""

    def __init__(self, kind, element, cells, search):
        self.kind = kind
        self.id = element.Id
        self.uid = element.UniqueId
        self.element = element
        self.cells = cells
        self.search = search.lower()
        self.sets = []        # sheets: names of the sheet sets it's in
        self.schedules = []   # sheets: UniqueIds of schedules placed on it
        self.revision = u""
        self.view_type = u""
        self.on_sheet = u""   # views: number of the sheet it's placed on
        self.block = None     # sheets: its title block, for name values
        self._values = None

    def values(self, project):
        if self._values is None:
            vals = dict(project)
            sources = [element_values(self.element)]
            if self.block is not None:
                sources.insert(0, element_values(self.block))
            for source in sources:   # later wins, but an empty value never hides a filled one
                for name, text in source.items():
                    if text or name not in vals:
                        vals[name] = text
            self._values = vals
        return self._values


def _text(param):
    if param is None or not param.HasValue:
        return u""
    if param.StorageType == DB.StorageType.String:
        return param.AsString() or u""
    return param.AsValueString() or u""


def element_values(element):
    """Every parameter of an element by its name, as the text Revit shows."""
    out = {}
    for p in element.Parameters:
        try:
            name, text = p.Definition.Name, _text(p)
        except Exception:
            continue  # a few internal parameters can't be read; they are never useful in a name
        # Two parameters can share a name: a sheet has its own "Sheet Number" and the (empty) one every view has.
        if text or name not in out:
            out[name] = text
    return out


def project_values(doc):
    return element_values(doc.ProjectInformation)


def _title_blocks(doc):
    """{sheet id: its first title block}, in one pass: a search per sheet took 15 s for 53 sheets."""
    out = {}
    for block in DB.FilteredElementCollector(doc).OfCategory(
            DB.BuiltInCategory.OST_TitleBlocks).WhereElementIsNotElementType():
        out.setdefault(compat.id_value(block.OwnerViewId), block)
    return out


def _mm(block, bip):
    p = block.get_Parameter(bip)
    return p.AsDouble() * 304.8 if p is not None and p.HasValue else 0.0


def _friendly(enum_value):
    """FloorPlan -> Floor Plan, ThreeD -> 3D View."""
    text = str(enum_value)
    return u"3D View" if text == "ThreeD" else re.sub(r"(?<=[a-z])(?=[A-Z])", u" ", text)


def sheets(doc):
    set_names = {}
    for sheet_set in DB.FilteredElementCollector(doc).OfClass(DB.ViewSheetSet):
        for view in sheet_set.Views:
            set_names.setdefault(compat.id_value(view.Id), []).append(sheet_set.Name)
    on_sheet = {}
    for inst in DB.FilteredElementCollector(doc).OfClass(DB.ScheduleSheetInstance):
        if not inst.IsTitleblockRevisionSchedule:
            sched = doc.GetElement(inst.ScheduleId)
            if sched is not None:
                on_sheet.setdefault(compat.id_value(inst.OwnerViewId), []).append(sched.UniqueId)
    blocks = _title_blocks(doc)
    out = []
    for sheet in DB.FilteredElementCollector(doc).OfClass(DB.ViewSheet):
        if sheet.IsPlaceholder or sheet.IsTemplate:
            continue
        block = blocks.get(compat.id_value(sheet.Id))
        size = names.paper_size(_mm(block, DB.BuiltInParameter.SHEET_WIDTH),
                                _mm(block, DB.BuiltInParameter.SHEET_HEIGHT)) if block is not None else u""
        rev = _text(sheet.get_Parameter(DB.BuiltInParameter.SHEET_CURRENT_REVISION))
        key = compat.id_value(sheet.Id)
        sets = sorted(set(set_names.get(key, [])))
        item = Item(SHEET, sheet, [sheet.SheetNumber, sheet.Name, u", ".join(sets), rev, size],
                    u"{} {}".format(sheet.SheetNumber, sheet.Name))
        item.sets, item.revision, item.schedules, item.block = sets, rev, on_sheet.get(key, []), block
        out.append(item)
    return sorted(out, key=lambda i: i.cells[0])


def views(doc):
    placed = {}
    for port in DB.FilteredElementCollector(doc).OfClass(DB.Viewport):
        sheet = doc.GetElement(port.SheetId)
        if sheet is not None:
            placed[compat.id_value(port.ViewId)] = sheet.SheetNumber
    out = []
    for view in DB.FilteredElementCollector(doc).OfClass(DB.View):
        if view.IsTemplate or view.ViewType in _NOT_DRAWINGS or not view.CanBePrinted:
            continue
        kind = _friendly(view.ViewType)
        number = placed.get(compat.id_value(view.Id), u"")
        scale = u"1:{}".format(view.Scale) if view.Scale > 1 and view.ViewType != DB.ViewType.ThreeD else u""
        item = Item(VIEW, view, [kind, view.Name, number, scale], view.Name)
        item.view_type, item.on_sheet = kind, number
        out.append(item)
    return sorted(out, key=lambda i: (i.view_type, i.cells[1].lower()))


def schedules(doc):
    placed = {}
    for inst in DB.FilteredElementCollector(doc).OfClass(DB.ScheduleSheetInstance):
        sheet = doc.GetElement(inst.OwnerViewId)
        if sheet is not None:
            placed.setdefault(compat.id_value(inst.ScheduleId), set()).add(sheet.SheetNumber)
    out = []
    for sched in DB.FilteredElementCollector(doc).OfClass(DB.ViewSchedule):
        if sched.IsTemplate or sched.IsTitleblockRevisionSchedule or sched.IsInternalKeynoteSchedule:
            continue
        on = u", ".join(sorted(placed.get(compat.id_value(sched.Id), [])))
        out.append(Item(SCHEDULE, sched, [sched.Name, on], sched.Name))
    return sorted(out, key=lambda i: i.cells[0].lower())


def dwg_setups(doc):
    return list(DB.BaseExportOptions.GetPredefinedSetupNames(doc))
