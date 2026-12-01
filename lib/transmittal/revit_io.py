# -*- coding: utf-8 -*-
"""Open, save and tidy up models without ever touching their central file."""
import glob
import os
import shutil

from Autodesk.Revit.DB import (
    DetachFromCentralOption,
    ModelPathUtils,
    OpenOptions,
    SaveAsOptions,
    SimpleWorksetConfiguration,
    TransmissionData,
    WorksharingSaveAsOptions,
)

from Autodesk.Revit.Exceptions import CannotOpenBothCentralAndLocalException

from transmittal import TransmittalError, worksets


class CentralAndLocalOpen(TransmittalError):
    pass


CENTRAL_AND_LOCAL = (
    "Revit won't open this model in the background, because its central file and a local copy of it "
    "can't be open in the same session, and one of them is open now.\n\n"
    "Close that model, then run Transmittal again."
)


def to_model_path(path):
    return ModelPathUtils.ConvertUserVisiblePathToModelPath(path)


def to_visible_path(model_path):
    return ModelPathUtils.ConvertModelPathToUserVisiblePath(model_path)


def open_model(app, model_path, workshared, keep_ids=None, audit=False, discard_worksets=False):
    """Open a model in the background, detached from central if it's workshared.

    keep_ids: list of workset id ints to open. None opens all worksets.
    Passing ids is the "fast" method: excluded worksets are never loaded.
    discard_worksets: open it as a single-user model. Every element is kept, but
    worksharing (and so every workset) is gone. Used for the merge pass.
    """
    options = OpenOptions()
    options.Audit = audit
    if workshared and discard_worksets:
        options.DetachFromCentralOption = DetachFromCentralOption.DetachAndDiscardWorksets
    elif workshared:
        options.DetachFromCentralOption = DetachFromCentralOption.DetachAndPreserveWorksets
        if keep_ids is not None:
            options.SetOpenWorksetsConfiguration(worksets.open_config(keep_ids))
    else:
        options.DetachFromCentralOption = DetachFromCentralOption.DoNotDetach
    try:
        return app.OpenDocumentFile(model_path, options)
    except CannotOpenBothCentralAndLocalException:
        raise CentralAndLocalOpen(CENTRAL_AND_LOCAL)


def set_transmitted(model_path, value):
    """Set a closed file's "transmitted" flag. Returns False if the file has no transmission data to change."""
    data = TransmissionData.ReadTransmissionData(model_path)
    if data is None:
        return False
    if data.IsTransmitted != value:
        data.IsTransmitted = value
        TransmissionData.WriteTransmissionData(model_path, data)
    return True


def save_as(doc, out_path):
    """Save a compact copy. A workshared model is saved as a new central file, with all worksets opening by default."""
    options = SaveAsOptions()
    options.OverwriteExistingFile = True
    options.Compact = True
    options.MaximumBackups = 1
    if doc.IsWorkshared:
        ws_options = WorksharingSaveAsOptions()
        ws_options.SaveAsCentral = True
        ws_options.OpenWorksetsDefault = SimpleWorksetConfiguration.AllWorksets
        options.SetWorksharingOptions(ws_options)
    doc.SaveAs(out_path, options)


def close_quietly(doc):
    if doc is None:
        return
    try:
        doc.Close(False)
    except Exception:
        pass


def remove_backups(out_path):
    """Delete the <name>_backup folder and the <name>.0001.rvt files Revit leaves behind."""
    base = os.path.splitext(out_path)[0]
    backup_dir = base + "_backup"
    if os.path.isdir(backup_dir):
        shutil.rmtree(backup_dir, ignore_errors=True)
    for numbered in glob.glob(base + ".[0-9][0-9][0-9][0-9].rvt"):
        try:
            os.remove(numbered)
        except OSError:
            pass
