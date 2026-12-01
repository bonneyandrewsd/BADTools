# -*- coding: utf-8 -*-
"""U-Value: check a wall, roof, floor or ceiling type against Approved Document L and size its insulation."""
import os

from pyrevit import forms

from bonneytools import compat, problem
from uvalue import dialog

uidoc = __revit__.ActiveUIDocument  # noqa: F821 (pyRevit global)
TOOL = "U-Value"
HERE = os.path.dirname(__file__)


def main():
    if not compat.is_supported():
        forms.alert("BAD Tools needs Revit {} or later.".format(compat.MIN_SUPPORTED), title=TOOL)
        return
    if uidoc is None or uidoc.Document.IsFamilyDocument:
        forms.alert("Open a project first.", title=TOOL)
        return
    try:
        dialog.show(uidoc)
    except Exception:
        problem.unexpected(TOOL, HERE, doc=uidoc.Document)


main()
