# -*- coding: utf-8 -*-
"""Shared Parameters.

In a project: see which shared parameters are loaded, pick categories, load several at once.
In the family editor: see which shared parameters this family has, and add several at once.
"""
import os
import traceback

from pyrevit import forms

from bonneytools import compat, problem
from param import ParamError, dialog

uiapp = __revit__  # noqa: F821 (pyRevit global)
TOOL = "Shared Parameters"
HERE = os.path.dirname(__file__)


def main():
    if not compat.is_supported():
        forms.alert("Param needs Revit {} or later.".format(compat.MIN_SUPPORTED), title="Param")
        return
    uidoc = uiapp.ActiveUIDocument
    if uidoc is None:
        forms.alert("Open a project or a family first.", title="Param")
        return
    doc = uidoc.Document
    mode = dialog.FAMILY if doc.IsFamilyDocument else dialog.PROJECT
    try:
        dialog.show(doc, uiapp.Application, mode, uidoc)
    except ParamError as ex:
        problem.show(TOOL, str(ex), HERE, doc=uidoc.Document, trace=traceback.format_exc())
    except Exception:
        problem.unexpected(TOOL, HERE, doc=uidoc.Document)


main()
