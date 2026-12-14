# -*- coding: utf-8 -*-
"""Remove by category: delete every element in the building categories ticked in the window.

A fixed list, not "what's in this model": closed models are read with their worksets closed, so most
elements can't be seen then. Levels, grids, views, sheets and links are never offered.
Curtain panels and mullions aren't listed: they go with their wall.
"""

CATEGORIES = [  # (label in the window, BuiltInCategory name)
    ("Casework", "OST_Casework"),
    ("Ceilings", "OST_Ceilings"),
    ("Columns", "OST_Columns"),
    ("Doors", "OST_Doors"),
    ("Electrical Equipment", "OST_ElectricalEquipment"),
    ("Electrical Fixtures", "OST_ElectricalFixtures"),
    ("Entourage", "OST_Entourage"),
    ("Floors", "OST_Floors"),
    ("Furniture", "OST_Furniture"),
    ("Furniture Systems", "OST_FurnitureSystems"),
    ("Generic Models", "OST_GenericModel"),
    ("Lighting Fixtures", "OST_LightingFixtures"),
    ("Mass", "OST_Mass"),
    ("Mechanical Equipment", "OST_MechanicalEquipment"),
    ("Parking", "OST_Parking"),
    ("Planting", "OST_Planting"),
    ("Plumbing Fixtures", "OST_PlumbingFixtures"),
    ("Railings", "OST_StairsRailing"),
    ("Ramps", "OST_Ramps"),
    ("Roads", "OST_Roads"),
    ("Roofs", "OST_Roofs"),
    ("Rooms", "OST_Rooms"),
    ("Site", "OST_Site"),
    ("Specialty Equipment", "OST_SpecialityEquipment"),
    ("Stairs", "OST_Stairs"),
    ("Structural Columns", "OST_StructuralColumns"),
    ("Structural Foundations", "OST_StructuralFoundation"),
    ("Structural Framing", "OST_StructuralFraming"),
    ("Topography", "OST_Topography"),
    ("Toposolid", "OST_Toposolid"),
    ("Walls", "OST_Walls"),
    ("Windows", "OST_Windows"),
]


def remove(doc, labels):
    """Delete every element in these categories. Returns (removed, refused) as {category name: count}."""
    from Autodesk.Revit.DB import BuiltInCategory, FilteredElementCollector
    from transmittal import cleanup

    found = []
    for label, ost in CATEGORIES:
        if label in labels:
            found.extend(FilteredElementCollector(doc).OfCategory(getattr(BuiltInCategory, ost))
                         .WhereElementIsNotElementType())
    return cleanup.delete_counted(doc, "Remove elements by category", found)
