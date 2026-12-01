# -*- coding: utf-8 -*-
"""Add to Families: add shared parameters to families loaded in this project,
without opening them. Each family is edited in the background and reloaded."""
import os
import traceback

from pyrevit import forms

from bonneytools import compat, problem
from param import ParamError, dialog

uiapp = __revit__  # noqa: F821 (pyRevit global)
TOOL = "Add to Families"
HERE = os.path.dirname(__file__)


def main():
    if not compat.is_supported():
        forms.alert("Param needs Revit {} or later.".format(compat.MIN_SUPPORTED), title="Param")
        return
    uidoc = uiapp.ActiveUIDocument
    if uidoc is None or uidoc.Document.IsFamilyDocument:
        forms.alert("Open a project first. In the family editor, use Shared Parameters instead.", title="Param")
        return
    try:
        dialog.show(uidoc.Document, uiapp.Application, dialog.ADD_TO_FAMS, uidoc)
    except ParamError as ex:
        problem.show(TOOL, str(ex), HERE, doc=uidoc.Document, trace=traceback.format_exc())
    except Exception:
        problem.unexpected(TOOL, HERE, doc=uidoc.Document)


main()
