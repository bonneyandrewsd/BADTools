# -*- coding: utf-8 -*-
"""Turn the window's choices into files. One item failing is noted and the rest carry on."""
import os
import time

from sheetexport import (Cancelled, IMAGE_CHOICES, PDF_CHOICES, REVIT_DEFAULT_DWG, SCHEDULE_CHOICES,
                         names)

SHEET_SET = u"Sheet set"
EACH, ONE, GROUP = "each", "one", "group"
VIEWS_GROUP = u"Views"


class Job(object):
    def __init__(self):
        self.sheets, self.views, self.schedules = [], [], []   # collect.Item, in list order
        self.pdf, self.pdf_choice = False, PDF_CHOICES[0]
        self.dwg, self.dwg_setup = False, REVIT_DEFAULT_DWG
        self.image, self.image_choice = False, IMAGE_CHOICES[0]
        self.sched, self.sched_choice = False, SCHEDULE_CHOICES[0]
        self.combine, self.group_by = EACH, SHEET_SET
        self.sheet_pattern = u"{Sheet Number}-{Sheet Name}-{Current Revision}"
        self.view_pattern = u"{View Name}"
        self.folder, self.per_format = u"", True
        self.set_name = u""
        self.advanced = {}     # sheetexport.advanced settings; {} = the defaults


class Result(object):
    def __init__(self, folder):
        self.folder = folder
        self.counts = {}       # "PDF" -> files written
        self.failures = []     # "A-1000 (DWG): reason"
        self.seconds = 0


def item_label(item):
    return u" ".join(c for c in item.cells[:2] if c) if item.kind == "sheet" else item.cells[1 if item.kind == "view" else 0]


def file_names(job, project):
    """{item.uid: file name without extension}, unique across sheets, views and schedules."""
    items = job.sheets + job.views + job.schedules
    raw = []
    for item in items:
        pattern = job.sheet_pattern if item.kind == "sheet" else job.view_pattern
        raw.append(names.render(pattern, item.values(project)) or names.render(item_label(item), {}) or u"Export")
    return dict(zip([i.uid for i in items], names.unique(raw)))


def pdf_files(job, project):
    """[(file name, [items])] for the PDF combine choice."""
    drawings = job.sheets + job.views
    if not drawings:
        return []
    if job.combine == EACH:
        named = file_names(job, project)
        return [(named[i.uid], [i]) for i in drawings]
    first = job.sheets[0].values(project) if job.sheets else project
    if job.combine == ONE:
        return [(names.group_name(job.sheet_pattern, first, job.set_name or u"Combined"), drawings)]

    def keys(item):
        if item.kind != "sheet":
            return [VIEWS_GROUP]
        if job.group_by == SHEET_SET:
            return item.sets
        value = item.values(project).get(job.group_by, u"")
        return [value] if value else []
    grouped = names.groups(drawings, keys)
    files = [names.group_name(job.sheet_pattern, g[0].values(project) if g[0].kind == "sheet" else first, key)
             for key, g in grouped.items()]
    return list(zip(names.unique(files), grouped.values()))


def _folder(job, kind):
    path = os.path.join(job.folder, kind) if job.per_format else job.folder
    if not os.path.isdir(path):
        os.makedirs(path)
    return path


def run(doc, job, project, report):
    """report(step, total, text) shows progress and raises Cancelled to stop."""
    from sheetexport import outputs as out  # Revit-only; imported late so the planning above stays testable
    started = time.time()
    result = Result(job.folder)
    named = file_names(job, project)
    tasks = []

    def add(kind, label, fn):
        tasks.append((kind, label, fn))

    if job.pdf:
        for name, group in pdf_files(job, project):
            add("PDF", name, lambda name=name, group=group: out.pdf(
                doc, _folder(job, "PDF"), name, [i.id for i in group], job.pdf_choice, job.advanced))
    for item in job.sheets + job.views:
        if job.dwg:
            add("DWG", item_label(item), lambda item=item: out.dwg(
                doc, _folder(job, "DWG"), named[item.uid], item.id, job.dwg_setup, job.advanced))
        if job.image:
            add("Image", item_label(item), lambda item=item: out.image(
                doc, _folder(job, "Images"), named[item.uid], item.id, job.image_choice, job.advanced))
    if job.sched and job.schedules:
        if job.sched_choice == SCHEDULE_CHOICES[0]:
            book = names.render(job.view_pattern, dict(project, **{u"View Name": u"Schedules"})) or u"Schedules"
            add("Excel", book, lambda: out.write_xlsx(
                os.path.join(_folder(job, "Schedules"), book + ".xlsx"),
                [(i.cells[0], out.schedule_table(i.element)) for i in job.schedules]))
        elif job.sched_choice.startswith("CSV"):
            for item in job.schedules:
                add("CSV", item.cells[0], lambda item=item: out.write_csv(
                    os.path.join(_folder(job, "Schedules"), named[item.uid] + ".csv"), out.schedule_table(item.element).rows()))
        else:
            for item in job.schedules:
                add("Excel", item.cells[0], lambda item=item: out.write_xlsx(
                    os.path.join(_folder(job, "Schedules"), named[item.uid] + ".xlsx"),
                    [(item.cells[0], out.schedule_table(item.element))]))

    for step, (kind, label, fn) in enumerate(tasks, 1):
        report(step, len(tasks), u"{} {}".format(kind, label))
        try:
            fn()
            result.counts[kind] = result.counts.get(kind, 0) + 1
        except Cancelled:
            raise
        except Exception as ex:
            result.failures.append(u"{} ({}): {}".format(label, kind, ex))
    result.seconds = time.time() - started
    return result
