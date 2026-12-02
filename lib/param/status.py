# -*- coding: utf-8 -*-
"""What the user has chosen for each parameter, and the status shown in the list.
Plain Python, no Revit."""

INSTANCE = "Instance"
TYPE = "Type"

# Categories with no types: a parameter on any of these must be Instance.
NO_TYPES = set(["rooms", "areas", "spaces", "sheets", "views", "project information"])

LOADED = "loaded"
NOT_LOADED = "not_loaded"
NEEDS_CATS = "needs_cats"
MISSING_CATS = "missing_cats"
WRONG_KIND = "wrong_kind"
GROUP_DIFFERS = "group_differs"  # loaded, but the user picked another properties group
CLASH = "clash"
READY = "ready"  # Add to Families: status unknown until each family is opened
NOT_IN_FILE = "not_in_file"  # in the project, but not in the chosen shared parameter file

# Statuses that can be ticked. NEEDS_CATS can be ticked, but Load asks for categories first.
LOADABLE = (NOT_LOADED, NEEDS_CATS, MISSING_CATS, GROUP_DIFFERS, READY)
NOT_IN_PROJECT = (NOT_LOADED, NEEDS_CATS)

# (label, theme colour key from theme.py) for the list
LABELS = {
    LOADED: (u"● Loaded", "Success"),
    NOT_LOADED: (u"○ Not loaded", "AccentText"),
    NEEDS_CATS: (u"○ Pick categories", "AccentText"),
    MISSING_CATS: (u"▲ Categories to add", "WarnText"),
    WRONG_KIND: (u"▲ Instance/Type differs", "WarnText"),
    GROUP_DIFFERS: (u"▲ Group to change", "WarnText"),
    CLASH: (u"■ Name clash", "Danger"),
    READY: (u"○ Ready", "AccentText"),
    NOT_IN_FILE: (u"■ Not in file", "Danger"),
}


class Choice(object):
    """Where the user wants one parameter to go."""

    def __init__(self, categories=None, kind=TYPE, group="Data"):
        self.categories = sorted(categories or [], key=lambda c: c.lower())
        self.kind = kind
        self.group = group or "Data"

    @property
    def categories_text(self):
        return ", ".join(self.categories)


def no_type_categories(categories):
    """The categories in the list that can't hold Type parameters."""
    return [c for c in categories if c.lower() in NO_TYPES]


def missing_categories(choice, bound):
    """Categories chosen that the bound parameter isn't on yet (case-insensitive)."""
    have = set(c.lower() for c in bound.categories)
    return [c for c in choice.categories if c.lower() not in have]


def group_differs(choice, bound):
    """True if the user picked a different properties group from the one it's in."""
    return (choice.group or "").lower() != (bound.group or "").lower()


def classify_family(choice, bound, clash):
    """Family editor: there are no categories, only 'in the family or not'."""
    if bound is None:
        return CLASH if clash else NOT_LOADED
    if bound.is_instance != (choice.kind == INSTANCE):
        return WRONG_KIND
    if group_differs(choice, bound):
        return GROUP_DIFFERS
    return LOADED


def classify_ready(choice, bound, clash):
    """Add to Families: Revit can't tell without opening each family, so every row is Ready."""
    return READY


def classify(choice, bound, clash):
    """The status of one parameter.

    choice: Choice (what the user picked; pre-filled from the project if already loaded)
    bound:  project.Bound if it's already a project parameter, else None
    clash:  True if the project has a *different* parameter with the same name
    """
    if bound is None:
        if clash:
            return CLASH
        return NOT_LOADED if choice.categories else NEEDS_CATS
    if bound.is_instance != (choice.kind == INSTANCE):
        return WRONG_KIND
    if missing_categories(choice, bound):
        return MISSING_CATS  # Load also moves the group, if that changed too
    if group_differs(choice, bound):
        return GROUP_DIFFERS
    return LOADED
