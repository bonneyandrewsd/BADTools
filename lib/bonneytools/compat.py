# -*- coding: utf-8 -*-
"""Revit version guards, so one codebase runs on Revit 2024 through the latest version."""
import os

from pyrevit import HOST_APP

MIN_SUPPORTED = 2024
REVIT_VERSION = int(HOST_APP.version)


def is_supported():
    return REVIT_VERSION >= MIN_SUPPORTED


def id_value(element_id):
    """ElementId as a plain int.

    Revit 2024 added ElementId.Value (64-bit) and Revit 2026 removed
    ElementId.IntegerValue, so try the new property first.
    """
    try:
        return int(element_id.Value)
    except AttributeError:
        return int(element_id.IntegerValue)


def is_central_itself(doc):
    """True when the open model is a central file opened directly, not a local copy of it.

    Not BasicFileInfo.IsCentral: that is true for locals too (Revit 2024, 26 Nov 2026).
    shortcut: a central opened through a mapped drive (N:\\) while Revit stores its UNC path reads as a local.
    """
    if not doc.IsWorkshared or doc.IsModelInCloud or not doc.PathName:
        return False
    from Autodesk.Revit.DB import ModelPathUtils
    central = ModelPathUtils.ConvertModelPathToUserVisiblePath(doc.GetWorksharingCentralModelPath())
    return os.path.normcase(os.path.abspath(central)) == os.path.normcase(os.path.abspath(doc.PathName))
