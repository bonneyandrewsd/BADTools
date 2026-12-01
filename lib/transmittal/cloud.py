# -*- coding: utf-8 -*-
"""ACC / BIM 360 cloud models, found through Revit's CollaborationCache folder.

Layout (not an official API, so all knowledge of it lives in this one module):
    %LOCALAPPDATA%\\Autodesk\\Revit\\Autodesk Revit <ver>\\CollaborationCache\\
        <account>\\<projectGuid>\\<modelGuid>.rvt          <- local copy (has unsynced work)
        <account>\\<projectGuid>\\CentralCache\\...          <- ignored
"""
import os
import re

from pyrevit import script
from System import Guid
from Autodesk.Revit.DB import BasicFileInfo, ModelPathUtils

from bonneytools import compat

_GUID = re.compile(r"^[0-9a-fA-F]{8}-([0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$")


class CachedCloudModel(object):
    def __init__(self, project_guid, model_guid, local_path, display_name):
        self.project_guid = project_guid
        self.model_guid = model_guid
        self.local_path = local_path
        self.display_name = display_name


def cache_root(version=None):
    version = version or compat.REVIT_VERSION
    return os.path.join(
        os.environ.get("LOCALAPPDATA", ""), "Autodesk", "Revit",
        "Autodesk Revit {}".format(version), "CollaborationCache",
    )


def _display_name(path, fallback):
    """BasicFileInfo.CentralPath looks like 'Autodesk Docs://Project/Model.rvt'. Show the part after '://'."""
    try:
        central = BasicFileInfo.Extract(path).CentralPath
        if central:
            return central.split("://", 1)[-1]
    except Exception:
        pass
    return fallback


def list_cached_models():
    root = cache_root()
    if not os.path.isdir(root):
        return []
    found = {}
    for account in os.listdir(root):
        account_dir = os.path.join(root, account)
        if not os.path.isdir(account_dir):
            continue
        for project in os.listdir(account_dir):
            project_dir = os.path.join(account_dir, project)
            if not (_GUID.match(project) and os.path.isdir(project_dir)):
                continue
            for fname in os.listdir(project_dir):
                stem, ext = os.path.splitext(fname)
                if ext.lower() != ".rvt" or not _GUID.match(stem):
                    continue
                path = os.path.join(project_dir, fname)
                key = (project.lower(), stem.lower())
                # Same model cached under two accounts: keep the newest copy.
                if key in found and os.path.getmtime(found[key].local_path) >= os.path.getmtime(path):
                    continue
                found[key] = CachedCloudModel(project, stem, path, _display_name(path, stem))
    return sorted(found.values(), key=lambda m: m.display_name.lower())


def region():
    """Cloud region string. 'US' and 'EMEA' are Revit's constants. Set it once per person in pyRevit config."""
    config = script.get_config()
    return config.get_option("cloud_region", ModelPathUtils.CloudRegionUS)


def to_model_path(cached):
    return ModelPathUtils.ConvertCloudGUIDsToCloudPath(
        region(), Guid(cached.project_guid), Guid(cached.model_guid)
    )


def find_cache_file(doc):
    """Local cache file for an open cloud model, or None."""
    cloud_path = doc.GetCloudModelPath()
    project = str(cloud_path.GetProjectGUID()).lower()
    model = str(cloud_path.GetModelGUID()).lower()
    for m in list_cached_models():
        if m.project_guid.lower() == project and m.model_guid.lower() == model:
            return m.local_path
    return None
