# -*- coding: utf-8 -*-
"""Shared parameters in families (ADR-003).

- add_in_family_editor(): the family editor is open; add to that family in one transaction.
- add_to_families(): from a project; open each family in memory, add, reload, close.
  All reloads sit in one TransactionGroup, so Ctrl+Z undoes the whole run.
"""
from Autodesk.Revit.DB import (
    Family,
    FamilyInstance,
    FamilySource,
    FamilySymbol,
    FilteredElementCollector,
    GroupTypeId,
    IFamilyLoadOptions,
    TransactionGroup,
)

from param import Cancelled, norm_guid, spfile, txn
from param.binder import _group_ids
from bonneytools.compat import id_value

ADDED, ALREADY, CLASH, FAILED = "added", "already had it", "skipped: name clash", "failed"
REMOVED, NOT_THERE = "removed", "wasn't there"
MOVED = "group changed"


class FamJob(object):
    """One shared parameter to add to a family."""

    def __init__(self, guid, name, is_instance, group_label):
        self.guid = guid
        self.name = name
        self.is_instance = is_instance
        self.group_label = group_label


class FamResult(object):
    def __init__(self, family_name, job, result, message=""):
        self.family_name = family_name
        self.job = job
        self.result = result
        self.message = message


class FamilyInfo(object):
    def __init__(self, family):
        self.family = family
        self.id = id_value(family.Id)
        self.name = family.Name
        self.category = family.FamilyCategory.Name if family.FamilyCategory is not None else "Other"


class KeepProjectValues(IFamilyLoadOptions):
    """Reload without overwriting type values people have changed in the project."""

    def OnFamilyFound(self, familyInUse, overwriteParameterValues):
        overwriteParameterValues.Value = False
        return True

    def OnSharedFamilyFound(self, sharedFamily, familyInUse, source, overwriteParameterValues):
        source.Value = FamilySource.Project
        overwriteParameterValues.Value = False
        return True


def editable_families(doc):
    """Loadable families that can be edited, sorted by category then name."""
    out = []
    for fam in FilteredElementCollector(doc).OfClass(Family):
        try:
            if fam.IsInPlace or not fam.IsEditable or fam.FamilyCategory is None:
                continue
        except Exception:
            continue
        out.append(FamilyInfo(fam))
    return sorted(out, key=lambda f: (f.category.lower(), f.name.lower()))


def families_of_selection(doc, element_ids):
    """Family ids (ints) for the elements selected in the model or the project browser."""
    found = set()
    for eid in element_ids:
        el = doc.GetElement(eid)
        family = None
        if isinstance(el, FamilyInstance) and el.Symbol is not None:
            family = el.Symbol.Family          # a placed door, chair...
        elif isinstance(el, FamilySymbol):
            family = el.Family                 # a type picked in the Project Browser
        elif isinstance(el, Family):
            family = el                        # a family picked in the Project Browser
        if family is not None:
            found.add(id_value(family.Id))     # nested families (handles etc.) are not included
    return found


def _existing(fm):
    """{guid: FamilyParameter} for shared parameters, and {lower name: FamilyParameter} for all."""
    by_guid, by_name = {}, {}
    for p in fm.Parameters:
        by_name[p.Definition.Name.lower()] = p
        if p.IsShared:
            by_guid[norm_guid(str(p.GUID))] = p
    return by_guid, by_name


def _move_group(param, groups, job, family_name):
    """The family already has it: put it in the job's properties group if that differs."""
    want = groups.get((job.group_label or "").lower())
    if want is None or param.Definition.GetGroupTypeId().TypeId == want.TypeId:
        return FamResult(family_name, job, ALREADY)
    try:
        param.Definition.SetGroupTypeId(want)
        return FamResult(family_name, job, MOVED, "now in " + job.group_label)
    except Exception as ex:
        return FamResult(family_name, job, FAILED, "couldn't change its group: {}".format(ex))


def _add_to_open_family(famdoc, defs, groups, jobs, family_name, move_groups=False):
    """Add jobs to an open family document. Call inside a transaction on famdoc.

    move_groups: also move parameters the family already has into the job's group. Only the
    family editor uses this; Add to Families leaves existing parameters alone (ADR-003).
    """
    fm = famdoc.FamilyManager
    by_guid, by_name = _existing(fm)
    results = []
    for job in jobs:
        if job.guid in by_guid:
            if move_groups:
                results.append(_move_group(by_guid[job.guid], groups, job, family_name))
            else:
                results.append(FamResult(family_name, job, ALREADY))
            continue
        if job.name.lower() in by_name:
            results.append(FamResult(family_name, job, CLASH,
                                     "the family has a different parameter called {}".format(job.name)))
            continue
        ext = defs.get(job.guid)
        if ext is None:
            results.append(FamResult(family_name, job, FAILED, "not in the shared parameter file"))
            continue
        group = groups.get((job.group_label or "").lower(), GroupTypeId.Data)
        try:
            fm.AddParameter(ext, group, job.is_instance)
            results.append(FamResult(family_name, job, ADDED))
        except Exception as ex:
            results.append(FamResult(family_name, job, FAILED, str(ex)))
    return results


def _remove_from_open_family(famdoc, jobs, family_name):
    """Delete the jobs' parameters (matched by GUID) from an open family. Call inside a transaction."""
    fm = famdoc.FamilyManager
    by_guid, _ = _existing(fm)
    results = []
    for job in jobs:
        p = by_guid.get(job.guid)
        if p is None:
            results.append(FamResult(family_name, job, NOT_THERE))
            continue
        try:
            fm.RemoveParameter(p)
            results.append(FamResult(family_name, job, REMOVED))
        except Exception as ex:
            results.append(FamResult(family_name, job, FAILED,
                                     "Revit refused (used in a formula or label?): {}".format(ex)))
    return results


def remove_in_family_editor(famdoc, jobs):
    """The family editor is open on famdoc: delete jobs in one transaction (one Ctrl+Z)."""
    title = famdoc.Title
    return txn.run(famdoc, "Param: remove shared parameters",
                   lambda: _remove_from_open_family(famdoc, jobs, title))


def _each_family(doc, family_infos, jobs, progress, change, group_name):
    """Open each family in memory, change(famdoc, name) -> results, reload if anything changed,
    close. All inside one TransactionGroup so Ctrl+Z undoes the whole run."""
    results = []
    tg = TransactionGroup(doc, group_name)
    tg.Start()
    try:
        for i, info in enumerate(family_infos):
            progress(i + 1, len(family_infos), info.name)
            famdoc = None
            try:
                famdoc = doc.EditFamily(info.family)
                res = change(famdoc, info.name)
                if any(r.result in (ADDED, REMOVED) for r in res):
                    famdoc.LoadFamily(doc, KeepProjectValues())
                results.extend(res)
            except Cancelled:
                raise
            except Exception as ex:
                results.extend(FamResult(info.name, j, FAILED, str(ex)) for j in jobs)
            finally:
                if famdoc is not None:
                    famdoc.Close(False)
        tg.Assimilate()
    except Exception:
        if tg.HasStarted() and not tg.HasEnded():
            tg.RollBack()
        raise
    return results


def remove_from_families(doc, family_infos, jobs, progress):
    """From a project: delete jobs' parameters from every family that has them, reloading each."""
    def change(famdoc, name):
        return txn.run(famdoc, "Param: remove shared parameters",
                       lambda: _remove_from_open_family(famdoc, jobs, name))
    return _each_family(doc, family_infos, jobs, progress, change,
                        "Param: remove shared parameters from families")


def add_in_family_editor(famdoc, app, sp_path, jobs):
    """The family editor is open on famdoc: add jobs in one transaction (one Ctrl+Z)."""
    groups = _group_ids()
    title = famdoc.Title

    def with_file(dfile):
        defs = spfile.definitions_by_guid(dfile)
        return txn.run(famdoc, "Param: add shared parameters",
                       lambda: _add_to_open_family(famdoc, defs, groups, jobs, title, move_groups=True))
    return spfile.open_file(app, sp_path, with_file)


def add_to_families(doc, app, sp_path, family_infos, jobs, progress):
    """From a project: add jobs to every family, reloading each one. Returns a list of FamResult.

    progress(step, total, text) is called before each family; it may raise Cancelled,
    which rolls the whole run back.
    """
    groups = _group_ids()

    def with_file(dfile):
        defs = spfile.definitions_by_guid(dfile)

        def change(famdoc, name):
            return txn.run(famdoc, "Param: add shared parameters",
                           lambda: _add_to_open_family(famdoc, defs, groups, jobs, name))
        return _each_family(doc, family_infos, jobs, progress, change,
                            "Param: add shared parameters to families")

    return spfile.open_file(app, sp_path, with_file)
