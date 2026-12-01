# -*- coding: utf-8 -*-
"""Where the transmittal comes from. Both modes end in the same SourceModel.

- from_file / from_cloud: closed-model mode (Revit Home screen)
- from_live:              model open; exports from a snapshot of your local
                          file, so unsynced work is included
"""
import os
import shutil
import tempfile

from pyrevit import HOST_APP
from System.IO import File
from Autodesk.Revit.DB import BasicFileInfo

from bonneytools import compat
from transmittal import TransmittalError, cloud, naming, revit_io, sheets, worksets


class SourceModel(object):
    def __init__(self, open_path, label, is_workshared, is_cloud, worksets_list,
                 live_doc=None, temp_dir=None, warnings=None, sheets_list=None, name_inputs=None):
        self.open_path = open_path          # ModelPath the exporter opens
        self.label = label                  # shown in the dialog title
        self.is_workshared = is_workshared
        self.is_cloud = is_cloud
        self.worksets = worksets_list       # [WorksetInfo]
        self.live_doc = live_doc            # set in live mode (used for the name preview)
        self.temp_dir = temp_dir            # snapshot folder, deleted by cleanup()
        self.warnings = warnings or []
        self.sheets = sheets_list or []     # [SheetInfo], sorted by number
        self.name_inputs = name_inputs or {}  # naming.read_inputs() of the model

    def cleanup(self):
        if self.temp_dir and os.path.isdir(self.temp_dir):
            shutil.rmtree(self.temp_dir, ignore_errors=True)


def _file_version(info):
    try:
        return int(info.Format)
    except (TypeError, ValueError):
        return None


def _is_open_in_revit(path):
    """Revit can't open a second copy of a file that's already open (common with non-workshared models)."""
    target = os.path.normcase(os.path.abspath(path))
    for doc in HOST_APP.app.Documents:
        if doc.PathName and os.path.normcase(os.path.abspath(doc.PathName)) == target:
            return True
    return False


def from_file(path):
    if _is_open_in_revit(path):
        raise TransmittalError(
            "That model is already open in Revit. Run Handover again and choose \"The open model\"."
        )
    info = BasicFileInfo.Extract(path)
    version = _file_version(info)
    warnings = []
    if version and version > compat.REVIT_VERSION:
        raise TransmittalError(
            "This model was saved in Revit {}. Open Revit {} or later to transmit it.".format(version, version)
        )
    if version and version < compat.REVIT_VERSION:
        warnings.append(
            "Model is from Revit {}. The transmittal will be upgraded to {}, which takes longer.".format(
                version, compat.REVIT_VERSION)
        )
    model_path = revit_io.to_model_path(path)
    ws = worksets.from_file(model_path) if info.IsWorkshared else []
    return _with_sheets(SourceModel(model_path, os.path.basename(path), info.IsWorkshared, False, ws, warnings=warnings))


def from_cloud(cached):
    info = BasicFileInfo.Extract(cached.local_path)
    model_path = cloud.to_model_path(cached)
    ws = []
    if info.IsWorkshared:
        try:
            ws = worksets.from_file(model_path)
        except Exception:
            # Fall back to the local cache copy, which has the same workset list.
            ws = worksets.from_file(revit_io.to_model_path(cached.local_path))
    return _with_sheets(SourceModel(model_path, cached.display_name, info.IsWorkshared, True, ws))


def _with_sheets(source):
    """A closed model: open it briefly in the background to read its sheets and Project Information."""
    source.sheets, source.name_inputs = sheets.read_closed(HOST_APP.app, source)
    return source


def _local_file(doc):
    if doc.IsModelInCloud:
        return cloud.find_cache_file(doc)
    return doc.PathName or None


def from_live(doc, save_first=False):
    """Snapshot the open model's local file, so unsynced (but saved) work is included.

    Your session, your local file and central are not changed, except for
    doc.Save() if you agreed to it (it saves locally and does not sync).
    """
    if save_first and doc.IsModified:
        doc.Save()

    label = doc.Title
    ws = worksets.from_document(doc)
    details = dict(sheets_list=sheets.list_sheets(doc), name_inputs=naming.read_inputs(doc))
    warnings = []
    if doc.IsModified:
        warnings.append("Unsaved changes are not included. Only work up to your last save is.")

    local = _local_file(doc)
    if local and os.path.isfile(local):
        temp_dir = tempfile.mkdtemp(prefix="transmittal_")
        snapshot = os.path.join(temp_dir, os.path.basename(local))
        try:
            File.Copy(local, snapshot, True)
            return SourceModel(revit_io.to_model_path(snapshot), label, doc.IsWorkshared,
                               doc.IsModelInCloud, ws, live_doc=doc, temp_dir=temp_dir, warnings=warnings, **details)
        except Exception as ex:
            shutil.rmtree(temp_dir, ignore_errors=True)
            copy_error = ex
    else:
        copy_error = "local file not found"

    # Couldn't snapshot: fall back to central (synced work only).
    if doc.IsModelInCloud:
        fallback = doc.GetCloudModelPath()
    elif doc.IsWorkshared:
        fallback = doc.GetWorksharingCentralModelPath()
    else:
        raise TransmittalError("Couldn't copy the model file ({}). Save the model and try again.".format(copy_error))
    warnings.append(
        "Couldn't copy your local file ({}), so this uses the last synced version. Sync first to include your changes.".format(copy_error)
    )
    return SourceModel(fallback, label, doc.IsWorkshared, doc.IsModelInCloud, ws, live_doc=doc, warnings=warnings,
                       **details)
