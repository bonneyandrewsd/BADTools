# -*- coding: utf-8 -*-
"""Transmittal file names: Project File Name + the splash sheet's revision. Run: py -3 tests/test_naming.py

naming.py uses .NET to strip accents. Under CPython a small stand-in (unicodedata) plays that part;
everything else is the real code.
"""
import json
import os
import sys
import types
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))


def _stub_dotnet():
    system = types.ModuleType("System")

    class String(str):
        def Normalize(self, form):
            return unicodedata.normalize(form, self)

    system.String = String
    glob = types.ModuleType("System.Globalization")
    glob.UnicodeCategory = types.SimpleNamespace(NonSpacingMark="Mn")
    glob.CharUnicodeInfo = types.SimpleNamespace(GetUnicodeCategory=unicodedata.category)
    text = types.ModuleType("System.Text")
    text.NormalizationForm = types.SimpleNamespace(FormD="NFD")
    sys.modules.update({"System": system, "System.Globalization": glob, "System.Text": text})


_stub_dotnet()
from transmittal import naming  # noqa: E402

with open(naming.OFFICE_CONFIG) as _f:  # the office file, not a personal override in %APPDATA%
    CONFIG = json.load(_f)
FALLBACK = {"ProjectNumber": "24017", "Originator": "ABC", "ProjectName": "Riverside"}


def test_config_names_the_parameter_and_has_no_date():
    assert CONFIG["file_name_param"] == "Project File Name"
    assert all(f["source"] != "date" for f in CONFIG["fields"])


def test_name_is_parameter_plus_revision():
    inputs = dict(FALLBACK, **{naming.PARAM_KEY: "24017-ABC-XX-ZZ-M3-A-0001"})
    name, missing, filled, from_param = naming.build(inputs, "P03", CONFIG)
    assert name == "24017-ABC-XX-ZZ-M3-A-0001-P03", name
    assert (missing, filled, from_param) == ([], [], True)


def test_empty_parameter_falls_back_to_old_rule():
    inputs = dict(FALLBACK, **{naming.PARAM_KEY: ""})
    name, _, _, from_param = naming.build(inputs, "P03", CONFIG)
    assert name == "24017-ABC-Riverside-P03", name
    assert from_param is False


def test_no_revision_gets_placeholder():
    inputs = dict(FALLBACK, **{naming.PARAM_KEY: "24017-ABC-XX-ZZ-M3-A-0001"})
    name, missing, filled, _ = naming.build(inputs, "", CONFIG)
    assert name == "24017-ABC-XX-ZZ-M3-A-0001-XX", name
    assert filled == ["Revision"] and missing == []


def test_sanitize_name_keeps_hyphens_and_drops_bad_characters():
    assert naming.sanitize_name(u"24017-ABC-XX-ZZ-M3-A-0001") == "24017-ABC-XX-ZZ-M3-A-0001"
    assert naming.sanitize_name(u"Café/Proj:1") == "CafeProj1"
    assert naming.sanitize_name(u"  ") == ""
    # The value in the office template (Project Information, 25 Nov 2026):
    assert naming.sanitize_name(u"XXXX-ABC-B01-ZZ-M3-A-PROJECT NAME") == "XXXX-ABC-B01-ZZ-M3-A-PROJECTNAME"
    assert naming.sanitize_name(u"-24017 -- ABC-") == "24017-ABC"


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("PASS " + name)
            except Exception as ex:
                print("FAIL {}: {!r}".format(name, ex))
                failed += 1
    sys.exit(1 if failed else 0)
