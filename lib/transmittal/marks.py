# -*- coding: utf-8 -*-
"""Remove by Mark: delete every element whose Mark is one of the values typed in the window.

Exact match (capitals and surrounding spaces ignored), never partial: "D1" must not catch door "D10".
parse() and is_marked() are plain Python (tested without Revit).
"""


def parse(text):
    """'NOT ISSUED, TEMP' -> ['NOT ISSUED', 'TEMP']. Empty parts and repeats (any capitals) dropped."""
    out, seen = [], set()
    for part in (text or "").split(","):
        value = part.strip()
        if value and value.lower() not in seen:
            seen.add(value.lower())
            out.append(value)
    return out


def is_marked(mark, wanted):
    return bool(mark) and mark.strip().lower() in set(w.lower() for w in wanted)


def remove(doc, wanted):
    """Delete the marked elements in one transaction. Returns {category name: elements removed}."""
    from Autodesk.Revit.DB import BuiltInParameter, FilteredElementCollector
    from transmittal import cleanup, txn

    by_cat, ids = {}, []
    for el in FilteredElementCollector(doc).WhereElementIsNotElementType():
        param = el.get_Parameter(BuiltInParameter.ALL_MODEL_MARK)
        if param is not None and is_marked(param.AsString(), wanted):
            name = el.Category.Name if el.Category is not None else "Other"
            by_cat[name] = by_cat.get(name, 0) + 1
            ids.append(el.Id)
    if ids:
        txn.run(doc, "Remove elements by Mark", lambda: cleanup._delete_ids(doc, ids))
    return by_cat
