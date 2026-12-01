# -*- coding: utf-8 -*-
"""Bundle linked models into <transmittal>\\Links and repoint the main model at them."""
import os

from System.IO import File
from Autodesk.Revit.DB import (
    BasicFileInfo,
    ExternalFileReferenceType,
    ExternalFileUtils,
    FilteredElementCollector,
    ImportInstance,
    PathType,
    RevitLinkInstance,
    TransmissionData,
)

from transmittal import revit_io
from bonneytools.compat import id_value

_KINDS = (ExternalFileReferenceType.RevitLink, ExternalFileReferenceType.CADLink)


class LinkRef(object):
    def __init__(self, kind, model_path, visible_path):
        self.kind = kind  # "RVT" or "CAD"
        self.model_path = model_path
        self.visible_path = visible_path
        self.is_cloud = model_path.CloudPath

    @property
    def file_name(self):
        return os.path.basename(self.visible_path)  # handles both '\' and '/'

    @property
    def key(self):
        return self.visible_path.lower()


def collect(doc):
    """Links that still have an instance in the cleaned model.

    Call this after worksets are deleted, so a link that was only on a
    removed workset is left out.
    """
    placed_types = set()
    for cls in (RevitLinkInstance, ImportInstance):
        for inst in FilteredElementCollector(doc).OfClass(cls):
            placed_types.add(id_value(inst.GetTypeId()))

    refs = {}
    for eid in ExternalFileUtils.GetAllExternalFileReferences(doc):
        if id_value(eid) not in placed_types:
            continue
        efr = ExternalFileUtils.GetExternalFileReference(doc, eid)
        if efr.ExternalFileReferenceType not in _KINDS:
            continue
        mp = efr.GetAbsolutePath()
        kind = "RVT" if efr.ExternalFileReferenceType == ExternalFileReferenceType.RevitLink else "CAD"
        ref = LinkRef(kind, mp, revit_io.to_visible_path(mp))
        refs[ref.key] = ref
    return list(refs.values())


def _is_workshared(ref):
    if ref.is_cloud:
        return True  # most cloud links are workshared. If not, the open retries below.
    return BasicFileInfo.Extract(ref.visible_path).IsWorkshared


def _copy_rvt(app, ref, dest):
    workshared = _is_workshared(ref)
    try:
        doc = revit_io.open_model(app, ref.model_path, workshared)
    except Exception:
        if not ref.is_cloud:
            raise
        doc = revit_io.open_model(app, ref.model_path, False)
    try:
        revit_io.save_as(doc, dest)
    finally:
        revit_io.close_quietly(doc)
    revit_io.remove_backups(dest)


def bundle(app, refs, links_dir):
    """Copy each link into links_dir. Returns (copied {source key: dest path}, warnings)."""
    copied, warnings = {}, []
    if refs and not os.path.isdir(links_dir):
        os.makedirs(links_dir)
    for ref in refs:
        dest = os.path.join(links_dir, ref.file_name)
        try:
            if ref.kind == "CAD":
                File.Copy(ref.visible_path, dest, True)
            else:
                _copy_rvt(app, ref, dest)
            copied[ref.key] = dest
        except Exception as ex:
            warnings.append("Link not included: {} ({})".format(ref.visible_path, ex))
    return copied, warnings


def repath(out_path, copied):
    """Point the saved model's links at the copies in the Links folder.

    The file is deliberately NOT flagged as "transmitted". On a workshared model
    that flag makes Revit show the "This model has been transmitted from some other
    location" prompt every time the recipient opens it. Handover already saves the
    output as a fresh, standalone central model, so the prompt isn't needed.
    """
    model_path = revit_io.to_model_path(out_path)
    data = TransmissionData.ReadTransmissionData(model_path)
    if data is None:
        return ["Couldn't read link data from the output, so links were not repointed."]
    for rid in data.GetAllExternalFileReferenceIds():
        efr = data.GetLastSavedReferenceData(rid)
        if efr.ExternalFileReferenceType not in _KINDS:
            continue
        key = revit_io.to_visible_path(efr.GetAbsolutePath()).lower()
        if key in copied:
            new_path = revit_io.to_model_path(copied[key])
            data.SetDesiredReferenceData(rid, new_path, PathType.Relative, True)
    data.IsTransmitted = False
    TransmissionData.WriteTransmissionData(model_path, data)
    return []
