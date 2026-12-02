# -*- coding: utf-8 -*-
"""U-Value targets (which Approved Document L limit applies) and the fire line. Run: py -3 tests/test_uvalue_targets.py"""
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from uvalue import data, fire, targets  # noqa: E402

REGS = data.load()["regulations"]


def test_new_dwelling_wall():
    t = targets.target(REGS, "2021", "dwelling", "new", "wall")
    assert t == {"u": 0.26, "threshold": None, "ref": "AD L 2021 Vol 1, Table 4.1"}, t


def test_new_element_roof():
    assert targets.target(REGS, "2021", "dwelling", "new_element", "roof")["u"] == 0.15


def test_renovated_cavity_wall():
    assert targets.needs_sub(REGS, "2021", "dwelling", "renovated", "wall") == ["wall_cavity", "wall_int_ext"]
    t = targets.target(REGS, "2021", "dwelling", "renovated", "wall", "wall_cavity")
    assert t["u"] == 0.55 and t["threshold"] == 0.70


def test_other_roof_needs_flat_or_pitched_in_2021_only():
    assert targets.needs_sub(REGS, "2021", "other", "new", "roof") == ["roof_flat", "roof_pitched"]
    assert targets.target(REGS, "2021", "other", "new", "roof", "roof_flat")["u"] == 0.18
    assert targets.needs_sub(REGS, "2026", "other", "new", "roof") == []
    assert targets.target(REGS, "2026", "other", "new", "roof")["u"] == 0.18


def test_residential_uses_volume_2():
    assert "Vol 2" in targets.target(REGS, "2021", "residential", "new", "wall")["ref"]


def test_edition_for():
    assert targets.edition_for(datetime.date(2027, 3, 23), REGS) == "2021"
    assert targets.edition_for(datetime.date(2027, 3, 24), REGS) == "2026"


def L(kind, masonry=False):
    return {"name": kind, "kind": kind, "mm": 100, "lambda": 0.5, "masonry": masonry}


def test_wall_kind():
    cavity = [L("solid", True), L("air_unvent"), L("insulation"), L("solid", True), L("solid")]
    internal = [L("solid", True), L("insulation"), L("solid")]
    assert targets.wall_kind(cavity) == "wall_cavity"
    assert targets.wall_kind(internal) == "wall_int_ext"


def test_fire():
    assert fire.line("F", "under_11", "dwelling", True)[0] == "info"
    assert fire.line("F", "11_18", "dwelling", True)[0] == "warn"
    assert fire.line("F", "11_18", "residential", True)[0] == "warn"
    assert fire.line("F", "11_18", "other", True)[0] == "info"
    assert fire.line("F", "18_plus", "residential", True)[0] == "stop"
    assert fire.line("F", "18_plus", "dwelling", True)[0] == "stop"
    assert fire.line("F", "18_plus", "other", True)[0] == "info"
    assert fire.line("A1", "18_plus", "dwelling", True)[0] == "info"
    assert fire.line("A2-s1,d0", "11_18", "dwelling", True)[0] == "info"
    assert fire.line("F", "18_plus", "dwelling", False)[0] == "info"
    level, head, detail = fire.line("F", "11_18", "dwelling", True)
    assert "A2-s1,d0" in detail and head.startswith("Fire:")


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
