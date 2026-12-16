# -*- coding: utf-8 -*-
"""Handover: create a clean, ISO-named transmittal with the worksets you choose removed.

Opens a start page where you pick the open model, a model on a drive, or a
cloud model. Your session, your local file and the central model are never changed.
"""
import os
import traceback

from pyrevit import HOST_APP, forms

from bonneytools import compat, problem
from transmittal import Cancelled, TransmittalError, dialog, exporter

uidoc = __revit__.ActiveUIDocument  # noqa: F821 (pyRevit global)
TOOL = "Transmittal"
HERE = os.path.dirname(__file__)


def _doc():
    return uidoc.Document if uidoc is not None else None


def _start_option(source):
    if source is None:
        return "not chosen yet"
    if source.live_doc is not None:
        return "The open model"
    return "A cloud model" if source.is_cloud else "A model on a drive"


def main():
    if not compat.is_supported():
        forms.alert("Transmittal needs Revit {} or later.".format(compat.MIN_SUPPORTED), title="Transmittal")
        return
    source = None
    try:
        source = dialog.choose_source(uidoc.Document if uidoc is not None else None)
        if source is None:
            return
        job = dialog.show(source)
        if job is None:
            return
        with forms.ProgressBar(title="Creating transmittal", cancellable=True) as bar:
            def report(step, total, text):
                if bar.cancelled:
                    raise Cancelled()
                bar.title = "{} ({}/{})".format(text, step, total)
                bar.update_progress(step, total)
            result = exporter.run(HOST_APP.app, source, job, report, uiapp=__revit__)  # noqa: F821
        dialog.show_result(result)
    except Cancelled:
        forms.alert("Transmittal cancelled. Nothing was created.", title="Transmittal")
    except TransmittalError as ex:
        problem.show(TOOL, u"{}\n\nYour model wasn't changed.".format(ex), HERE, doc=_doc(),
                     trace=traceback.format_exc(), extra=[("Start option", _start_option(source))])
    except Exception:
        problem.unexpected(TOOL, HERE, doc=_doc(), extra=[("Start option", _start_option(source))])
    finally:
        if source is not None:
            source.cleanup()


main()
