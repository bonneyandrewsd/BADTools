# -*- coding: utf-8 -*-
"""Loading: bind shared parameters to categories, all in one undoable transaction.

Safety rules (ADR-001):
- match by GUID, never by name;
- never switch an existing parameter between Instance and Type (that loses values);
- only ever add categories to an existing parameter, never remove them;
- the properties group may be changed (it's display only; values are kept).
"""
from Autodesk.Revit.DB import (
    ForgeTypeId,
    GroupTypeId,
    InstanceBinding,
    LabelUtils,
    ParameterUtils,
    SharedParameterElement,
)
from System import Guid

from param import spfile, txn

ADDED, EXTENDED, UNCHANGED, FAILED = "added", "updated", "unchanged", "failed"


class Job(object):
    def __init__(self, guid, name, categories, is_instance, group_label, def_id=None):
        self.guid = guid  # None for a project parameter that isn't shared: then def_id finds it
        self.def_id = def_id
        self.name = name
        self.categories = categories
        self.is_instance = is_instance
        self.group_label = group_label


class Outcome(object):
    def __init__(self, job, result, message=""):
        self.job = job
        self.result = result
        self.message = message

    @property
    def ok(self):
        return self.result != FAILED


def bindable_categories(doc):
    """{lower-case name: Category} for every category that can take project parameters."""
    out = {}
    for c in doc.Settings.Categories:
        if c.AllowsBoundParameters:
            out[c.Name.lower()] = c
    return out


def _group_ids():
    out = {"other": ForgeTypeId()}
    for g in ParameterUtils.GetAllBuiltInGroups():
        try:
            out[LabelUtils.GetLabelForGroup(g).lower()] = g
        except Exception:
            pass
    return out


def group_labels():
    """Every properties group name Revit knows (as shown in Properties), sorted, plus Other."""
    labels = set(["Other"])
    for g in ParameterUtils.GetAllBuiltInGroups():
        try:
            labels.add(LabelUtils.GetLabelForGroup(g))
        except Exception:
            pass
    return sorted(labels, key=lambda s: s.lower())


def _get_binding(bmap, definition):
    try:
        return bmap[definition]
    except Exception:
        return None


def _one(doc, app, defs, cats_by_name, groups, job):
    cats = [cats_by_name[c.lower()] for c in job.categories if c.lower() in cats_by_name]
    unknown = [c for c in job.categories if c.lower() not in cats_by_name]
    note = " (not found in this project: {})".format(", ".join(unknown)) if unknown else ""
    if not cats:
        return Outcome(job, FAILED, "none of its categories exist in this project" + note)
    ext = defs.get(job.guid)
    if ext is None:
        return Outcome(job, FAILED, "not in the shared parameter file")

    bmap = doc.ParameterBindings
    spe = SharedParameterElement.Lookup(doc, Guid(job.guid))
    idef = spe.GetDefinition() if spe is not None else None
    binding = _get_binding(bmap, idef) if idef is not None else None

    if binding is None:
        catset = app.Create.NewCategorySet()
        for c in cats:
            catset.Insert(c)
        if job.is_instance:
            new_binding = app.Create.NewInstanceBinding(catset)
        else:
            new_binding = app.Create.NewTypeBinding(catset)
        group = groups.get((job.group_label or "").lower(), GroupTypeId.Data)
        if bmap.Insert(ext, new_binding, group):
            return Outcome(job, ADDED, note.strip())
        return Outcome(job, FAILED, "Revit refused it (is there a project parameter with the same name?)")

    if isinstance(binding, InstanceBinding) != job.is_instance:
        return Outcome(job, FAILED, "already loaded as {}; change it by hand in Project Parameters".format(
            "Instance" if isinstance(binding, InstanceBinding) else "Type"))

    changes = []
    # Properties group: lives on the definition, so moving it keeps every value.
    want = groups.get((job.group_label or "").lower())  # None = unknown label: leave it alone
    if want is not None and idef.GetGroupTypeId().TypeId != want.TypeId:
        idef.SetGroupTypeId(want)
        changes.append("moved to " + job.group_label)

    missing = [c for c in cats if not binding.Categories.Contains(c)]
    if missing:
        for c in missing:
            binding.Categories.Insert(c)
        if not bmap.ReInsert(idef, binding, idef.GetGroupTypeId()):
            return Outcome(job, FAILED, "Revit refused the extra categories")
        changes.append("added " + ", ".join(c.Name for c in missing))

    if not changes:
        return Outcome(job, UNCHANGED, note.strip())
    return Outcome(job, EXTENDED, "; ".join(changes) + note)


REMOVED = "removed"


def _has_value(param):
    if param is None or not param.HasValue:
        return False
    try:
        text = param.AsString()
        if text is not None:
            return text.strip() != ""
    except Exception:
        pass
    return True


def _definition(doc, job):
    """The parameter's definition: by GUID for shared parameters, else by its element id."""
    if job.guid:
        spe = SharedParameterElement.Lookup(doc, Guid(job.guid))
    else:
        spe = doc.GetElement(job.def_id) if job.def_id is not None else None
    return spe.GetDefinition() if spe is not None else None


def count_values(doc, job, category_names):
    """How many elements and types have a value in this parameter (what removing would lose)."""
    from Autodesk.Revit.DB import FilteredElementCollector  # local: only needed here
    cats = bindable_categories(doc)
    key = Guid(job.guid) if job.guid else _definition(doc, job)
    if key is None:
        return 0
    n = 0
    for name in category_names:
        cat = cats.get(name.lower())
        if cat is None:
            continue
        for el in FilteredElementCollector(doc).OfCategoryId(cat.Id):
            if _has_value(el.get_Parameter(key)):
                n += 1
    return n


def remove(doc, jobs):
    """Delete these project parameters (like Manage > Project Parameters > Delete), in one
    transaction. Families keep their own copies. Returns a list of Outcome."""
    bmap = doc.ParameterBindings

    def work():
        results = []
        for job in jobs:
            try:
                idef = _definition(doc, job)
                if idef is None or _get_binding(bmap, idef) is None:
                    results.append(Outcome(job, UNCHANGED, "wasn't a project parameter"))
                elif not job.guid:  # not shared: unbinding would leave a hidden ParameterElement behind
                    doc.Delete(job.def_id)
                    results.append(Outcome(job, REMOVED))
                elif bmap.Remove(idef):
                    results.append(Outcome(job, REMOVED))
                else:
                    results.append(Outcome(job, FAILED, "Revit refused to remove it"))
            except Exception as ex:
                results.append(Outcome(job, FAILED, str(ex)))
        return results
    return txn.run(doc, "Param: remove parameters", work)


def apply(doc, app, sp_path, jobs):
    """Load or extend every job in one transaction. Returns a list of Outcome."""
    cats_by_name = bindable_categories(doc)
    groups = _group_ids()

    def with_file(dfile):
        defs = spfile.definitions_by_guid(dfile)

        def work():
            results = []
            for job in jobs:
                try:
                    results.append(_one(doc, app, defs, cats_by_name, groups, job))
                except Exception as ex:
                    results.append(Outcome(job, FAILED, str(ex)))
            return results
        return txn.run(doc, "Param: load shared parameters", work)

    return spfile.open_file(app, sp_path, with_file)
