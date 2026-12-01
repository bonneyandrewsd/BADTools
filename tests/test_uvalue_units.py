# -*- coding: utf-8 -*-
"""U-Value's Revit helpers that need no Revit: units and how placed walls move. Run: py -3 tests/test_uvalue_units.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from uvalue import revit_io  # noqa: E402  (must import without Revit)


def test_units():
    assert abs(revit_io.mm_to_ft(90) - 0.295276) < 1e-6
    assert abs(revit_io.mm_to_ft(120) - 0.393701) < 1e-6
    assert abs(revit_io.ft_to_mm(0.295276) - 90) < 1e-3


def test_wall_groups():
    # WALL_KEY_REF_PARAM: 0 wall centreline, 1 core centreline, 2 finish face ext, 3 finish face int,
    # 4 core face ext, 5 core face int
    assert revit_io.wall_group(2) == revit_io.wall_group(4) == "keep their outer face"
    assert revit_io.wall_group(3) == revit_io.wall_group(5) == "keep their inner face (the outer face moves)"
    assert revit_io.wall_group(0) == revit_io.wall_group(1) == "both faces move"


def test_layer_kind():
    assert revit_io.layer_kind("Insulation", "Air") == "air_unvent"
    assert revit_io.layer_kind("Insulation", "Air Space, 50mm") == "air_unvent"
    assert revit_io.layer_kind("Insulation", "Rigid insulation") == "insulation"
    assert revit_io.layer_kind("Structure", "Brick, Common") == "solid"
    assert revit_io.layer_kind("Membrane", "Vapour Retarder") == "solid"


def _layers():
    return [{"revit_index": 0, "material": "Brick", "kind": "solid"},
            {"revit_index": 1, "material": "Rigid insulation", "kind": "insulation"},
            {"revit_index": 2, "material": "Plasterboard", "kind": "solid"}]


def test_saved_choices_follow_the_material():
    saved = {"layers": {"1": {"material": "Rigid insulation", "kind": "between_timber"},
                        "2": {"material": "Brick", "kind": "air_vent"}},  # stale: layer 2 is plasterboard now
             "ins": 1, "ins_material": "Rigid insulation"}
    layers = revit_io.apply_saved(_layers(), saved)
    assert layers[1]["kind"] == "between_timber"
    assert layers[2]["kind"] == "solid"  # the stale entry is ignored
    assert revit_io.saved_ins(layers, saved) == 1


def test_saved_insulation_index_must_still_match():
    # A layer was added on the outside in Revit: index 1 is now the brick.
    layers = [{"revit_index": 0, "material": "Render", "kind": "solid"},
              {"revit_index": 1, "material": "Brick", "kind": "solid"},
              {"revit_index": 2, "material": "Rigid insulation", "kind": "insulation"}]
    assert revit_io.saved_ins(layers, {"ins": 1, "ins_material": "Rigid insulation"}) is None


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
