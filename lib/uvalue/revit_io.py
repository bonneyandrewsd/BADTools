# -*- coding: utf-8 -*-
"""Revit side of U-Value: read a type's layers, count where it's used, update the insulation layer, and
remember per-type and per-project choices (Extensible Storage). Revit imports stay inside functions, so the
plain helpers (units, wall groups, layer kinds) are testable without Revit (tests/test_uvalue_units.py).

Layer order: walls exterior to interior (Revit's order); roofs and ceilings top (outside) to bottom;
exposed floors are reversed, since their underside faces outside.
"""
from __future__ import division

import json

from uvalue import data

FT_PER_MM = 1 / 304.8
SCHEMA_GUID = "6f1d3c2a-8b4e-4f7a-9c51-2e0b7d4a1c93"  # BAD Tools U-Value choices; never change it
MASONRY = ("brick", "block", "stone", "sandstone", "granite")

_GROUPS = {0: "both faces move", 1: "both faces move",
           2: "keep their outer face", 4: "keep their outer face",
           3: "keep their inner face (the outer face moves)", 5: "keep their inner face (the outer face moves)"}
_OTHER = {"floor": "keep their top", "roof": "keep their base", "ceiling": "keep their underside"}


def mm_to_ft(mm):
    return mm * FT_PER_MM


def ft_to_mm(ft):
    return ft / FT_PER_MM


def wall_group(location_line):
    """How a placed wall moves when its type gets thicker, from its Location Line (WALL_KEY_REF_PARAM)."""
    return _GROUPS.get(location_line, "both faces move")


INSULATING = ("insulation", "between_timber")


def apply_saved(layers, saved):
    """Saved per-layer choices on top of the layers read from Revit. An entry only applies while the layer at
    that index still has the material it was saved with (a layer added or removed in Edit Assembly shifts them)."""
    entries = saved.get("layers", {})
    for layer in layers:
        entry = entries.get(str(layer["revit_index"]))
        if entry and entry.get("material") == layer["material"]:
            layer.update(dict((k, v) for k, v in entry.items() if k != "material"))
    return layers


def saved_ins(layers, saved):
    """The list index of the saved insulation layer, if it's still the same insulating layer; else None."""
    for n, layer in enumerate(layers):
        if (layer["revit_index"] == saved.get("ins") and layer["material"] == saved.get("ins_material")
                and layer["kind"] in INSULATING):
            return n
    return None


def layer_kind(function, material_name):
    """Kind for a Revit layer. Revit's "Thermal/Air Layer" function is called Insulation in the API."""
    if function == "Insulation":
        return "air_unvent" if "air" in (material_name or u"").lower().split(",")[0].split() else "insulation"
    return "solid"


# ---- Revit from here on ---------------------------------------------------------------------------------

def _category(type_elem):
    from Autodesk.Revit.DB import CeilingType, FloorType, RoofType, WallType
    for cls, name in ((WallType, "wall"), (FloorType, "floor"), (RoofType, "roof"), (CeilingType, "ceiling")):
        if isinstance(type_elem, cls):
            return name
    return None


def type_name(t):
    """An element type's name (Element.Name can fail on types under IronPython 3)."""
    from Autodesk.Revit.DB import BuiltInParameter
    p = t.get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM)
    return p.AsString() if p is not None else u"Type {}".format(t.Id)


def is_external(type_elem):
    """Only exterior wall types get the fire line."""
    from Autodesk.Revit.DB import WallFunction, WallType
    return isinstance(type_elem, WallType) and type_elem.Function == WallFunction.Exterior


def all_types(doc):
    """[(label, type)] for every layered wall, floor, roof and ceiling type, sorted."""
    from Autodesk.Revit.DB import FilteredElementCollector, HostObjAttributes
    out = []
    for t in FilteredElementCollector(doc).OfClass(HostObjAttributes):
        if element_of(t) is not None:
            out.append((u"{}: {}".format(t.Category.Name, type_name(t)), t))
    return sorted(out, key=lambda pair: pair[0])


def element_of(type_elem):
    """wall | roof | floor for the calculation (ceilings are roofs: heat flows up), or None if not layered."""
    cat = _category(type_elem)
    if cat is None or type_elem.GetCompoundStructure() is None:
        return None
    return "roof" if cat == "ceiling" else cat


def read_type(type_elem, lib):
    """(element, layers) with layers outside to inside, each with revit_index and the library match applied,
    then the saved per-layer choices on top."""
    doc = type_elem.Document
    cs = type_elem.GetCompoundStructure()
    saved = load_choices(type_elem)
    layers = []
    for i, rl in enumerate(cs.GetLayers()):
        mat = doc.GetElement(rl.MaterialId)
        mat_name = mat.Name if mat is not None else u""
        kind = layer_kind(str(rl.Function), mat_name)
        match = data.match_material(mat_name, lib["materials"]["materials"]) if kind == "solid" else None
        layer = {
            "name": mat_name or u"Layer {}".format(i + 1), "material": mat_name, "revit_index": i, "kind": kind,
            "mm": round(ft_to_mm(rl.Width), 1), "lambda": match["lambda"] if match else None,
            "mu": match.get("mu") if match else None, "sd": match.get("sd") if match else None,
            "bridge": None, "masonry": any(m in (match or {}).get("name", u"").lower() for m in MASONRY),
            "source": u"Library" if match else (u"ISO 6946" if kind.startswith("air") else u"λ needed"),
        }
        layers.append(layer)
    apply_saved(layers, saved)
    element = element_of(type_elem)
    if _category(type_elem) == "floor":
        layers.reverse()
    return element, layers


def usage(doc, type_elem):
    """{"count": n, "groups": [(label, n)]}: how many placed elements use the type, and which way they'll grow."""
    from Autodesk.Revit.DB import BuiltInParameter, FilteredElementCollector
    placed = [e for e in FilteredElementCollector(doc).OfCategoryId(type_elem.Category.Id).WhereElementIsNotElementType()
              if e.GetTypeId() == type_elem.Id]
    cat = _category(type_elem)
    counts = {}
    for e in placed:
        if cat == "wall":
            p = e.get_Parameter(BuiltInParameter.WALL_KEY_REF_PARAM)
            label = wall_group(p.AsInteger() if p is not None else 0)
        else:
            label = _OTHER.get(cat, "")
        counts[label] = counts.get(label, 0) + 1
    return {"count": len(placed), "groups": sorted(counts.items(), key=lambda kv: -kv[1])}


def _material(doc, name, from_id):
    """The material called name, else a copy of the layer's current material renamed to it."""
    from Autodesk.Revit.DB import FilteredElementCollector, Material
    for m in FilteredElementCollector(doc).OfClass(Material):
        if m.Name == name:
            return m.Id
    current = doc.GetElement(from_id)
    if current is not None:
        return current.Duplicate(name).Id
    return Material.Create(doc, name)


def update_type(doc, type_elem, revit_index, mm, product_name=None, new_name=None, choices=None):
    """Set one layer's width (and material when the product changed), in one Undo-able transaction.
    new_name: duplicate the type first and change the copy. Returns the type that was changed."""
    from uvalue import txn

    def change():
        target = type_elem.Duplicate(new_name) if new_name else type_elem
        cs = target.GetCompoundStructure()
        cs.SetLayerWidth(revit_index, mm_to_ft(mm))
        if product_name and doc.GetElement(cs.GetMaterialId(revit_index)) is not None \
                and doc.GetElement(cs.GetMaterialId(revit_index)).Name != product_name:
            cs.SetMaterialId(revit_index, _material(doc, product_name, cs.GetMaterialId(revit_index)))
        target.SetCompoundStructure(cs)
        if choices is not None:
            _write(target, choices)
        return target

    return txn.run(doc, "BAD Tools: U-Value", change)


def _schema():
    from System import Guid, String
    from Autodesk.Revit.DB.ExtensibleStorage import AccessLevel, Schema, SchemaBuilder
    guid = Guid(SCHEMA_GUID)
    schema = Schema.Lookup(guid)
    if schema is None:
        b = SchemaBuilder(guid)
        b.SetSchemaName("BADToolsUValue")
        b.SetReadAccessLevel(AccessLevel.Public)
        b.SetWriteAccessLevel(AccessLevel.Public)
        b.AddSimpleField("json", String)
        schema = b.Finish()
    return schema


def load_choices(elem):
    """The dict saved on a type or on Project Information, or {}."""
    from System import String
    from System import Guid
    from Autodesk.Revit.DB.ExtensibleStorage import Schema
    schema = Schema.Lookup(Guid(SCHEMA_GUID))
    if schema is None:
        return {}
    entity = elem.GetEntity(schema)
    if entity is None or not entity.IsValid():
        return {}
    try:
        return json.loads(entity.Get[String]("json") or "{}")
    except ValueError:
        return {}


def _write(elem, choices):
    from System import String
    from Autodesk.Revit.DB.ExtensibleStorage import Entity
    schema = _schema()
    entity = Entity(schema)
    entity.Set[String]("json", json.dumps(choices))
    elem.SetEntity(entity)


def save_choices(doc, elem, choices):
    """Save in its own transaction (e.g. project settings on Close)."""
    from uvalue import txn
    txn.run(doc, "BAD Tools: U-Value settings", lambda: _write(elem, choices))
