# -*- coding: utf-8 -*-
"""Reading the shared parameter file through Revit.

Revit keeps one shared parameter file per user (Manage > Shared Parameters). Param
points Revit at the chosen file only while it reads or loads, then puts the user's
setting back exactly as it was.
"""
import os

from Autodesk.Revit.DB import LabelUtils

from param import ParamError, norm_guid


class SpParam(object):
    """One parameter in the shared parameter file."""

    def __init__(self, name, guid, group, description, datatype):
        self.name = name
        self.guid = guid
        self.group = group
        self.description = description
        self.datatype = datatype


def current_path(app):
    """The file set in Revit right now, or "" if none (or it no longer exists)."""
    path = app.SharedParametersFilename or ""
    return path if path and os.path.isfile(path) else ""


def open_file(app, path, fn):
    """Point Revit at path, call fn(definition_file), then restore the user's setting."""
    if not path or not os.path.isfile(path):
        raise ParamError("Shared parameter file not found:\n{}".format(path))
    original = app.SharedParametersFilename
    try:
        app.SharedParametersFilename = path
        dfile = app.OpenSharedParameterFile()
        if dfile is None:
            raise ParamError("Revit could not read this shared parameter file:\n{}".format(path))
        return fn(dfile)
    finally:
        try:
            app.SharedParametersFilename = original or ""
        except Exception:
            pass


def _datatype_label(definition):
    try:
        return LabelUtils.GetLabelForSpec(definition.GetDataType())
    except Exception:
        return ""


def read_params(app, path):
    """Every parameter in the file, as a list of SpParam."""
    def collect(dfile):
        out = []
        for group in dfile.Groups:
            for d in group.Definitions:
                out.append(SpParam(d.Name, norm_guid(str(d.GUID)), group.Name,
                                   d.Description or "", _datatype_label(d)))
        return out
    return open_file(app, path, collect)


def definitions_by_guid(dfile):
    """{guid: ExternalDefinition}, for loading. Only valid inside open_file()."""
    out = {}
    for group in dfile.Groups:
        for d in group.Definitions:
            out[norm_guid(str(d.GUID))] = d
    return out
