# -*- coding: utf-8 -*-
"""What the open project already has: bound shared parameters and parameter names."""
from Autodesk.Revit.DB import (
    FilteredElementCollector,
    InstanceBinding,
    LabelUtils,
    SharedParameterElement,
)

from param import norm_guid


class Bound(object):
    """A shared parameter that is bound (a project parameter) in this project."""

    def __init__(self, name, guid, is_instance, categories, group, def_id=None):
        self.name = name
        self.guid = guid
        self.is_instance = is_instance
        self.categories = categories  # set of category names
        self.group = group            # properties group label, e.g. "Identity Data"
        self.def_id = def_id          # the parameter's ElementId (needed for non-shared ones: no GUID)


class ProjectState(object):
    def __init__(self, bound, names, plain=None):
        self.bound = bound        # {guid: Bound}
        self.names = names        # {lower-case name: set of guids; None = not a shared parameter}
        self.plain = plain or []  # [Bound] project parameters that aren't shared (guid None)

    def clash_for(self, name, guid):
        """True if the project has a different parameter with this name."""
        others = self.names.get((name or "").lower(), set()) - set([guid])
        return bool(others)


def _group_label(definition):
    try:
        return LabelUtils.GetLabelForGroup(definition.GetGroupTypeId())
    except Exception:
        return "Other"


def scan(doc):
    bound = {}
    names = {}
    plain = []

    it = doc.ParameterBindings.ForwardIterator()
    it.Reset()
    while it.MoveNext():
        definition = it.Key
        binding = it.Current
        element = doc.GetElement(definition.Id)
        cats = set(c.Name for c in binding.Categories)
        is_instance = isinstance(binding, InstanceBinding)
        if isinstance(element, SharedParameterElement):
            guid = norm_guid(str(element.GuidValue))
            bound[guid] = Bound(definition.Name, guid, is_instance, cats, _group_label(definition), definition.Id)
            names.setdefault(definition.Name.lower(), set()).add(guid)
        else:
            plain.append(Bound(definition.Name, None, is_instance, cats, _group_label(definition), definition.Id))
            names.setdefault(definition.Name.lower(), set()).add(None)

    # Shared parameters that came in with families but aren't project parameters
    for spe in FilteredElementCollector(doc).OfClass(SharedParameterElement):
        names.setdefault(spe.Name.lower(), set()).add(norm_guid(str(spe.GuidValue)))

    return ProjectState(bound, names, plain)


def scan_family(famdoc):
    """The same picture for an open family: its shared parameters and all parameter names.
    categories is empty: a family has one category, set in Family Category and Parameters."""
    bound = {}
    names = {}
    for p in famdoc.FamilyManager.Parameters:
        name = p.Definition.Name
        if p.IsShared:
            guid = norm_guid(str(p.GUID))
            bound[guid] = Bound(name, guid, p.IsInstance, set(), _group_label(p.Definition))
            names.setdefault(name.lower(), set()).add(guid)
        else:
            names.setdefault(name.lower(), set()).add(None)
    return ProjectState(bound, names)
