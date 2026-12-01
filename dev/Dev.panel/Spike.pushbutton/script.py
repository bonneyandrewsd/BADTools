# -*- coding: utf-8 -*-
"""Spike: checks the Revit API behaviour the transmittal relies on, on this Revit version.

Run it once on Revit 2024 and once on the latest version, against a COPY of a
workshared test model. Results are printed as a PASS/FAIL table. It writes
only to a temp folder and never touches central.
Run it from the Home screen first: that alone proves the zero-doc button works.
"""
import os
import tempfile
import traceback

from pyrevit import HOST_APP, forms, script

from bonneytools import compat
from transmittal import cloud, revit_io, worksets
from System.Collections.Generic import HashSet
from Autodesk.Revit.DB import ElementId, TransmissionData

out = script.get_output()
app = HOST_APP.app
results = []


def check(name, fn):
    try:
        detail = fn()
        results.append([name, "PASS", detail or ""])
    except Exception as ex:
        results.append([name, "FAIL", "{}: {}".format(type(ex).__name__, ex)])
        out.print_code(traceback.format_exc())


def main():
    doc_open = __revit__.ActiveUIDocument is not None  # noqa: F821
    results.append(["Button runs with no model open", "PASS" if not doc_open else "SKIP",
                    "" if not doc_open else "Run again from the Home screen to test this"])
    results.append(["Revit version", "INFO", str(compat.REVIT_VERSION)])

    path = forms.pick_file(file_ext="rvt", title="Pick a COPY of a workshared test model")
    if not path:
        return
    mp = revit_io.to_model_path(path)
    temp = tempfile.mkdtemp(prefix="transmittal_spike_")
    state = {}

    def read_worksets():
        state["ws"] = worksets.from_file(mp)
        return "{} user worksets".format(len(state["ws"]))
    check("GetUserWorksetInfo on a closed file", read_worksets)
    if not state.get("ws") or len(state["ws"]) < 2:
        out.print_table(results, columns=["Check", "Result", "Detail"])
        forms.alert("The test model needs at least 2 user worksets.")
        return

    victim = forms.SelectFromList.show(state["ws"], name_attr="name", title="Workset to delete in the test",
                                       multiselect=False)
    if not victim:
        return
    keep = [w.id for w in state["ws"] if w.id != victim.id]

    def export(fast):
        def run():
            doc = revit_io.open_model(app, mp, True, keep_ids=keep if fast else None)
            out_path = os.path.join(temp, "{}.rvt".format("fast" if fast else "safe"))
            try:
                deleted, failed = worksets.delete(doc, [victim.id])
                if failed:
                    raise Exception("CanDeleteWorkset said no: {}".format(failed))
                if not fast:
                    state["unused"] = doc.GetUnusedElements(HashSet[ElementId]()).Count
                revit_io.save_as(doc, out_path)
            finally:
                revit_io.close_quietly(doc)
            revit_io.remove_backups(out_path)
            left = worksets.remaining_in_file(revit_io.to_model_path(out_path), [victim.name])
            if left:
                raise Exception("Workset still in output: {}".format(left))
            state["output"] = out_path
            return "deleted '{}', output check clean".format(victim.name)
        return run

    check("Fast: delete a CLOSED workset, save, check output", export(True))
    check("Safe: delete an OPEN workset, save, check output", export(False))
    check("GetUnusedElements (empty set = all categories)",
          lambda: "{} purgeable elements".format(state.get("unused", "?")))

    def transmission():
        data = TransmissionData.ReadTransmissionData(revit_io.to_model_path(state["output"]))
        return "{} external references".format(data.GetAllExternalFileReferenceIds().Count)
    check("TransmissionData read on the output", transmission)

    def cache():
        models = cloud.list_cached_models()
        names = ", ".join(m.display_name for m in models[:3])
        return "{} cloud models in {} ({})".format(len(models), cloud.cache_root(), names)
    check("CollaborationCache scan", cache)

    if doc_open:
        live = __revit__.ActiveUIDocument.Document  # noqa: F821
        def copy_local():
            src = cloud.find_cache_file(live) if live.IsModelInCloud else live.PathName
            from System.IO import File
            File.Copy(src, os.path.join(temp, "snapshot.rvt"), True)
            return "copied {}".format(src)
        check("Copy the open model's local file", copy_local)

    out.print_md("## Transmittal spike: Revit {}".format(compat.REVIT_VERSION))
    out.print_table(results, columns=["Check", "Result", "Detail"])
    out.print_md("Temp output: `{}`".format(temp))


main()
