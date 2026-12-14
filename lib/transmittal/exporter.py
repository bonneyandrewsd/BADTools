# -*- coding: utf-8 -*-
"""The shared export process.

    open detached → delete excluded worksets → (remove elements by Mark, then by category) → (merge kept worksets into one model)
    → (remove links and imports) → (remove sheets) → (delete views not on sheets) → (purge)
    → save → check → (bundle links) → log
"""
import os
import shutil
import tempfile
import time

from Autodesk.Revit.DB import BasicFileInfo

from transmittal import (Cancelled, TransmittalError, categories, cleanup, dialogs, links, log, marks, revit_io, sheets,
                         txn, worksets)

LINKS_REMOVE = "remove"   # strip Revit links, CAD links/imports, point clouds (consultants add their own)
LINKS_BUNDLE = "bundle"   # copy linked models into a Links folder next to the output


class TransmittalJob(object):
    def __init__(self, output_root, file_name, exclude=None, delete_views=False,
                 keep_3d=False, purge=False, links_mode=LINKS_REMOVE, keep_worksets=False,
                 audit=False, fast=True, remove_sheets=None, splash="", revision="", marks=None,
                 categories=None):
        self.output_root = output_root
        self.file_name = file_name          # without .rvt; also the output folder's name
        self.exclude = exclude or []        # [WorksetInfo]
        self.delete_views = delete_views
        self.keep_3d = keep_3d
        self.purge = purge
        self.links_mode = links_mode
        self.keep_worksets = keep_worksets  # False = merge kept worksets into one single-user model
        self.audit = audit
        self.fast = fast
        self.remove_sheets = remove_sheets or []  # sheet numbers; never the splash sheet
        self.splash = splash                # "A000 – Cover", for the record
        self.revision = revision            # the splash sheet's current revision, for the record
        self.marks = marks or []            # remove elements whose Mark is one of these (exact match)
        self.categories = categories or []  # remove every element in these (labels in categories.CATEGORIES)

    @property
    def exclude_ids(self):
        return [w.id for w in self.exclude]

    @property
    def exclude_names(self):
        return [w.name for w in self.exclude]


class TransmittalResult(object):
    def __init__(self):
        self.output_path = None
        self.log_path = None
        self.method = None
        self.merged = False
        self.deleted_worksets = []
        self.links_removed = 0
        self.imports_removed = 0
        self.sheets_removed = 0
        self.views_deleted = 0
        self.purged = 0
        self.links = []
        self.cascade_losses = {}   # category -> elements lost from KEPT worksets
        self.mark_removed = {}     # category -> elements removed by Mark
        self.mark_losses = {}      # category -> unmarked elements lost with them (e.g. doors in a marked wall)
        self.cat_removed = {}      # category -> elements removed by category
        self.cat_losses = {}       # category -> other elements lost with them
        self.warnings = []
        self.seconds = 0


class _OutputCheckFailed(Exception):
    pass


STEPS = [
    "Opening a detached copy",
    "Removing worksets",
    "Removing elements by Mark or category",
    "Merging kept worksets into one model",
    "Removing links and imports",
    "Removing sheets",
    "Deleting views not on sheets",
    "Purging unused",
    "Saving the transmittal",
    "Checking the output",
    "Bundling linked models",
    "Writing the log",
]


def run(app, source, job, report=None, uiapp=None):
    """Create the transmittal. report(step, total, text) is called before each step and may raise Cancelled.

    uiapp: pass __revit__ so any Revit pop-up during the export is recorded in the log.
    """
    report = report or (lambda *a: None)
    started = time.time()
    result = TransmittalResult()
    result.warnings.extend(source.warnings)

    use_fast = job.fast and source.is_workshared and bool(job.exclude)
    with dialogs.Watch(uiapp) as popups, txn.QuietFailures(app) as failures:
        try:
            _attempt(app, source, job, result, use_fast, report)
        except (Cancelled, revit_io.CentralAndLocalOpen):
            raise  # the safe method wouldn't help with these
        except Exception as ex:
            if not use_fast:
                raise
            result.warnings.append("Fast method didn't fully work ({}). Re-ran with all worksets open.".format(ex))
            _attempt(app, source, job, result, False, report)
    result.warnings.extend("Revit showed a pop-up during export: {}".format(d) for d in popups.seen)
    result.warnings.extend(failures.notes())

    result.seconds = int(time.time() - started)
    report(len(STEPS), len(STEPS), STEPS[-1])
    result.log_path = log.write(source, job, result)
    return result


def _attempt(app, source, job, result, fast, report):
    result.method = "fast" if fast else "safe"
    total = len(STEPS)
    step = lambda n: report(n, total, STEPS[n - 1])  # noqa: E731
    excluded = set(job.exclude_ids)
    kept_ids = set(w.id for w in source.worksets if w.id not in excluded)
    merge = source.is_workshared and not job.keep_worksets
    result.merged = merge

    step(1)
    doc = revit_io.open_model(
        app, source.open_path, source.is_workshared,
        keep_ids=list(kept_ids) if fast else None, audit=job.audit,
    )
    stage_dir = None
    out_path = None
    link_refs = []
    try:
        step(2)
        if source.is_workshared and job.exclude:
            before = log.count_by_category(doc, kept_ids)
            deleted, failed = worksets.delete(doc, job.exclude_ids)
            if failed:
                raise TransmittalError("Revit wouldn't delete these worksets: {}".format(", ".join(failed)))
            after = log.count_by_category(doc, kept_ids)
            result.deleted_worksets = deleted
            result.cascade_losses = dict(
                (cat, before[cat] - after.get(cat, 0)) for cat in before if after.get(cat, 0) < before[cat]
            )

        step(3)
        if job.marks:
            result.mark_removed, result.mark_losses, found = _remove_elements(doc, marks.remove, job.marks, result)
            if not found:
                result.warnings.append("No element has the Mark {}. Check the spelling.".format(
                    " or ".join(job.marks)))
        if job.categories:
            result.cat_removed, result.cat_losses, _ = _remove_elements(doc, categories.remove, job.categories, result)

        step(4)
        if merge:
            # Revit can't switch worksharing off in an open model. So: save the cleaned
            # model to a temp file, check the excluded worksets are really gone, then
            # reopen it with "discard worksets". Every kept element stays; no worksets remain.
            stage_dir = tempfile.mkdtemp(prefix="handover_merge_")
            stage_path = os.path.join(stage_dir, "stage.rvt")
            revit_io.save_as(doc, stage_path)
            revit_io.close_quietly(doc)
            doc = None
            if job.exclude:
                _check_excluded_gone(stage_path, job.exclude_names)
            doc = revit_io.open_model(app, revit_io.to_model_path(stage_path), True, discard_worksets=True)

        step(5)
        if job.links_mode == LINKS_REMOVE:
            result.links_removed, result.imports_removed = cleanup.remove_links_and_imports(doc)

        step(6)
        if job.remove_sheets:
            result.sheets_removed = sheets.remove(doc, job.remove_sheets)
            if result.sheets_removed < len(job.remove_sheets):
                result.warnings.append("{} of {} sheets to remove weren't found in the model.".format(
                    len(job.remove_sheets) - result.sheets_removed, len(job.remove_sheets)))

        step(7)
        if job.delete_views:
            result.views_deleted = cleanup.delete_views_not_on_sheets(doc, job.keep_3d)

        step(8)
        if job.purge:
            result.purged = cleanup.purge_unused(doc)

        step(9)
        name = job.file_name
        folder = os.path.join(job.output_root, name)
        if not os.path.isdir(folder):
            os.makedirs(folder)
        out_path = os.path.join(folder, name + ".rvt")
        if job.links_mode == LINKS_BUNDLE:
            link_refs = links.collect(doc)
        revit_io.save_as(doc, out_path)
    finally:
        revit_io.close_quietly(doc)
        if stage_dir:
            shutil.rmtree(stage_dir, ignore_errors=True)

    revit_io.remove_backups(out_path)
    revit_io.set_transmitted(revit_io.to_model_path(out_path), False)  # never hand over a "transmitted" model
    result.output_path = out_path

    step(10)
    if merge:
        if BasicFileInfo.Extract(out_path).IsWorkshared:
            raise _OutputCheckFailed("the output still has worksets")
    elif source.is_workshared and job.exclude:
        _check_excluded_gone(out_path, job.exclude_names)

    step(11)
    if link_refs:
        copied, warns = links.bundle(app, link_refs, os.path.join(os.path.dirname(out_path), "Links"))
        result.warnings.extend(warns)
        result.warnings.extend(links.repath(out_path, copied))
        result.links = [os.path.basename(p) for p in copied.values()]


def _remove_elements(doc, remove, wanted, result):
    """Run marks.remove or categories.remove. Returns (removed, also lost with them, whether any matched)."""
    before = log.count_by_category(doc)
    removed, refused = remove(doc, wanted)
    after = log.count_by_category(doc)
    lost = dict((cat, before[cat] - after.get(cat, 0) - removed.get(cat, 0)) for cat in before)
    if refused:
        result.warnings.append("Revit wouldn't remove these, so they are still in the transmittal: {}.".format(
            ", ".join("{} {}".format(n, cat) for cat, n in sorted(refused.items()))))
    return removed, dict((cat, n) for cat, n in lost.items() if n > 0), bool(removed or refused)


def _check_excluded_gone(path, excluded_names):
    leftover = worksets.remaining_in_file(revit_io.to_model_path(path), excluded_names)
    if leftover:
        raise _OutputCheckFailed("still in file: {}".format(", ".join(leftover)))
