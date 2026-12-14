# -*- coding: utf-8 -*-
"""Transmittal record (a formatted Excel sheet next to the output) and element counts for the hosted-element check."""
import datetime
import io
import os

from Autodesk.Revit.DB import CategoryType, FilteredElementCollector

from bonneytools import __version__, compat


def count_by_category(doc, workset_ids=None):
    """Model elements per category, counting only elements on the given worksets (None = all)."""
    counts = {}
    for el in FilteredElementCollector(doc).WhereElementIsNotElementType():
        cat = el.Category
        if cat is None or cat.CategoryType != CategoryType.Model:
            continue
        if workset_ids is not None and el.WorksetId.IntegerValue not in workset_ids:
            continue
        counts[cat.Name] = counts.get(cat.Name, 0) + 1
    return counts


def _duration(seconds):
    minutes, secs = divmod(int(seconds), 60)
    return "{} min {} s".format(minutes, secs) if minutes else "{} s".format(secs)


LOST_WITH = " (not chosen, hosted on a removed element)"


def _removals(job, result):
    """The removals the user asked for: [(title, what they typed or ticked, removed, also lost)]."""
    both = [("Removed by Mark", job.marks, result.mark_removed, result.mark_losses),
            ("Removed by category", job.categories, result.cat_removed, result.cat_losses)]
    return [r for r in both if r[1]]


def write(source, job, result):
    """Write the transmittal record as a formatted Excel sheet. If that ever fails, fall back to CSV."""
    try:
        return _write_xlsx(source, job, result)
    except Exception as ex:
        result.warnings.append("Couldn't write the Excel log ({}), so a CSV was written instead.".format(ex))
        return _write_csv(source, job, result)


def _write_xlsx(source, job, result):
    from transmittal.xlsx import Sheet

    folder = os.path.dirname(result.output_path)
    name = os.path.splitext(os.path.basename(result.output_path))[0]
    path = os.path.join(folder, "Transmittal_{}.xlsx".format(name))
    excluded = set(job.exclude_ids)

    sheet = Sheet("Transmittal")
    sheet.title("Transmittal record")
    sheet.subtitle(name + ".rvt")

    sheet.section("Details")
    sheet.row("Created", datetime.datetime.now().strftime("%d %B %Y, %H:%M"))
    sheet.row("Created by", os.environ.get("USERNAME", ""))
    sheet.row("Source model", source.label)
    sheet.row("Source type", "Cloud model (ACC / BIM 360)" if source.is_cloud else "File")
    sheet.row("Exported from", "The open model (includes unsynced work)" if source.live_doc is not None
              else "A closed model")
    sheet.row("Saved to", result.output_path)
    sheet.row("Splash sheet", job.splash or "None chosen (the model has no sheets)")
    sheet.row("Revision", job.revision or "None issued on the splash sheet")
    sheet.row("Revit / BAD Tools version", "Revit {}  /  BAD Tools {}".format(compat.REVIT_VERSION, __version__))
    sheet.row("Time taken", "{}  ({} method)".format(_duration(result.seconds), result.method))

    if source.is_workshared:
        sheet.section("Worksets")
        sheet.row("Included", sorted(w.name for w in source.worksets if w.id not in excluded))
        sheet.row("Removed", list(result.deleted_worksets))
        sheet.row("In the transmittal", "None. The included worksets were merged into one model."
                  if result.merged else "Kept as worksets")

    sheet.section("Clean-up")
    if job.links_mode == "remove":
        sheet.row("Links and imports", "Removed: {} link(s), {} import(s)".format(
            result.links_removed, result.imports_removed))
    else:
        sheet.row("Linked models copied to Links folder", list(result.links))
    sheet.row("Views not on sheets", "{} deleted".format(result.views_deleted) if job.delete_views else "Kept")
    sheet.row("Purge unused", "{} element(s) purged".format(result.purged) if job.purge else "Not run")

    if result.cascade_losses:
        sheet.section("Also removed from included worksets (hosted on removed elements)")
        sheet.table_header("Category", "Elements removed")
        for cat, n in sorted(result.cascade_losses.items()):
            sheet.row(cat, n, warn=True)

    for title, wanted, removed, losses in _removals(job, result):
        sheet.section(title + ": " + ", ".join(wanted))
        sheet.table_header("Category", "Elements removed")
        for cat, n in sorted(removed.items()):
            sheet.row(cat, n)
        if not removed:
            sheet.row("None", "No elements were removed", warn=True)
        for cat, n in sorted(losses.items()):
            sheet.row(cat + LOST_WITH, n, warn=True)

    sheet.section("Warnings")
    if result.warnings:
        for i, w in enumerate(result.warnings, 1):
            sheet.row("Warning {}".format(i), w, warn=True)
    else:
        sheet.row("Warnings", "None")

    return sheet.save(path)


def _write_csv(source, job, result):
    folder = os.path.dirname(result.output_path)
    name = os.path.splitext(os.path.basename(result.output_path))[0]
    path = os.path.join(folder, "Transmittal_{}.csv".format(name))
    rows = [
        ["Transmittal", name],
        ["Created", datetime.datetime.now().strftime("%Y-%m-%d %H:%M")],
        ["Created by", os.environ.get("USERNAME", "")],
        ["Revit version", compat.REVIT_VERSION],
        ["BAD Tools version", __version__],
        ["Source", source.label],
        ["Splash sheet", job.splash],
        ["Revision", job.revision],
        ["Source type", "cloud" if source.is_cloud else "file"],
        ["Mode", "live" if source.live_doc is not None else "closed"],
        ["Method", result.method],
        ["Duration (s)", result.seconds],
        [],
        ["Worksets included"] + sorted(w.name for w in source.worksets if w.id not in set(job.exclude_ids)),
        ["Worksets removed"] + list(result.deleted_worksets),
        ["Worksets in output", "none (merged into one model)" if result.merged else "kept"],
        ["Links and imports", job.links_mode],
        ["Links removed", result.links_removed],
        ["Imports removed", result.imports_removed],
        ["Views deleted", result.views_deleted],
        ["Elements purged", result.purged],
        ["Links bundled"] + list(result.links),
        [],
        ["Removed from KEPT worksets (hosted on removed elements)"],
    ]
    rows += [["", cat, n] for cat, n in sorted(result.cascade_losses.items())] or [["", "none"]]
    for title, wanted, removed, losses in _removals(job, result):
        rows += [[], [title] + list(wanted)]
        rows += [["", cat, n] for cat, n in sorted(removed.items())] or [["", "none"]]
        rows += [["", cat + LOST_WITH, n] for cat, n in sorted(losses.items())]
    rows += [[], ["Warnings"]] + [["", w] for w in result.warnings]

    # Text mode with utf-8-sig (Excel then reads accents correctly). Works on IronPython 2.7 and 3.4.
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        for row in rows:
            f.write(u",".join(_csv_cell(c) for c in row) + u"\r\n")
    return path


def _csv_cell(value):
    text = u"{}".format(value)
    if any(ch in text for ch in u',"\n\r'):
        text = u'"' + text.replace(u'"', u'""') + u'"'
    return text
