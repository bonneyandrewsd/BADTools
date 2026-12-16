# -*- coding: utf-8 -*-
"""Export: sheets, views and schedules to PDF, DWG, images and Excel/CSV, named from parameters.

Exporting never changes the model; only saving an export set does (one small element).
"""
import os

from pyrevit import forms

from bonneytools import compat, problem
from sheetexport import Cancelled, dialog, run

uidoc = __revit__.ActiveUIDocument  # noqa: F821 (pyRevit global)
TOOL = "Export"
HERE = os.path.dirname(__file__)


def main():
    if not compat.is_supported():
        forms.alert("Export needs Revit {} or later.".format(compat.MIN_SUPPORTED), title=TOOL)
        return
    doc = uidoc.Document
    try:
        job, project = dialog.show(doc)
        if job is None:
            return
        with forms.ProgressBar(title="Exporting", cancellable=True) as bar:
            def report(step, total, text):
                if bar.cancelled:
                    raise Cancelled()
                bar.title = u"{} ({}/{})".format(text, step, total)
                bar.update_progress(step, total)
            result = run.run(doc, job, project, report)
        dialog.show_done(result)
    except Cancelled:
        forms.alert("Export cancelled. Files already written are kept.", title=TOOL)
    except Exception:
        problem.unexpected(TOOL, HERE, doc=doc)


main()
