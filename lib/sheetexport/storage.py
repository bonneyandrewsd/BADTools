# -*- coding: utf-8 -*-
"""Export sets live in the model (one small DataStorage element), so everyone on the project sees them after a sync."""
from Autodesk.Revit import DB
from Autodesk.Revit.DB.ExtensibleStorage import AccessLevel, DataStorage, Entity, Schema, SchemaBuilder
from System import Guid, String

from sheetexport import sets

# Never change: models already saved with this id would lose their sets.
_SCHEMA_ID = Guid("6f1d8a52-3c4b-4e1f-9a7d-0b5c2e8f4a31")
_FIELD = "SetsJson"


def _schema():
    schema = Schema.Lookup(_SCHEMA_ID)
    if schema is not None:
        return schema
    builder = SchemaBuilder(_SCHEMA_ID)
    builder.SetSchemaName("BADToolsExportSets")
    builder.SetReadAccessLevel(AccessLevel.Public)
    builder.SetWriteAccessLevel(AccessLevel.Public)
    builder.AddSimpleField(_FIELD, String)
    return builder.Finish()


def _holder(doc, schema):
    for ds in DB.FilteredElementCollector(doc).OfClass(DataStorage):
        if ds.GetEntity(schema).IsValid():
            return ds
    return None


def load(doc):
    schema = Schema.Lookup(_SCHEMA_ID)
    if schema is None:
        return {}
    holder = _holder(doc, schema)
    if holder is None:
        return {}
    return sets.loads(holder.GetEntity(schema).Get[String](_FIELD))


def save(doc, all_sets):
    """Writes every set in one transaction. Raises if the model is read-only or another person has the element."""
    schema = _schema()
    t = DB.Transaction(doc, "Save export sets")
    t.Start()
    try:
        holder = _holder(doc, schema) or DataStorage.Create(doc)
        entity = Entity(schema)
        entity.Set[String](_FIELD, sets.dumps(all_sets))
        holder.SetEntity(entity)
        t.Commit()
    except Exception:
        if t.HasStarted() and not t.HasEnded():
            t.RollBack()
        raise
