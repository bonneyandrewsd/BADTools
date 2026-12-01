# -*- coding: utf-8 -*-
"""U-Value data files and loader. Run: py -3 tests/test_uvalue_data.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from uvalue import data  # noqa: E402

D = data.load()

# Which element keys each table must have (the official tables differ).
EXPECTED = {
    ("2021", "vol1", "new"): ["roof", "wall", "floor"],
    ("2021", "vol1", "new_element"): ["roof", "wall", "floor"],
    ("2021", "vol1", "renovated"): ["roof", "wall_cavity", "wall_int_ext", "floor"],
    ("2021", "vol2", "new"): ["roof_flat", "roof_pitched", "wall", "floor"],
    ("2021", "vol2", "new_element"): ["roof_flat", "roof_pitched", "wall", "floor"],
    ("2021", "vol2", "renovated"): ["roof_ceiling", "roof_rafters", "roof_flat", "wall_cavity", "wall_int_ext", "floor"],
    ("2026", "vol1", "new"): ["roof", "wall", "floor"],
    ("2026", "vol1", "new_element"): ["roof", "wall", "floor"],
    ("2026", "vol1", "renovated"): ["roof", "wall_cavity", "wall_int_ext", "floor"],
    ("2026", "vol2", "new"): ["roof", "wall", "floor"],
    ("2026", "vol2", "new_element"): ["roof", "wall", "floor"],
    ("2026", "vol2", "renovated"): ["roof", "wall_cavity", "wall_int_ext", "floor"],
}


def _product(name):
    return [p for p in D["insulation"]["products"] if p["name"] == name][0]


def test_every_limit_present():
    eds = D["regulations"]["editions"]
    for (ed, vol, work), keys in EXPECTED.items():
        table = eds[ed][vol][work]
        assert table.get("source"), (ed, vol, work)
        for k in keys:
            lim = table[k]
            values = [lim["threshold"], lim["improved"]] if work == "renovated" else [lim["u"]]
            for v in values:
                assert 0.1 <= v <= 3.0, (ed, vol, work, k, v)
    assert D["regulations"]["start_2026"] == "2027-03-24"


def test_known_limits():
    eds = D["regulations"]["editions"]
    assert eds["2021"]["vol1"]["new"]["wall"]["u"] == 0.26
    assert eds["2021"]["vol1"]["new_element"]["roof"]["u"] == 0.15
    assert eds["2021"]["vol1"]["renovated"]["wall_int_ext"] == {"threshold": 0.70, "improved": 0.30}
    assert eds["2021"]["vol2"]["new"]["roof_flat"]["u"] == 0.18
    assert eds["2026"]["vol2"]["renovated"]["roof"]["improved"] == 0.18


def _walk(node, has_source, path):
    if isinstance(node, dict):
        here = has_source or bool(node.get("source"))
        for k, v in node.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                assert here, "no source for " + "/".join(path + [k])
            _walk(v, here, path + [str(k)])
    elif isinstance(node, list):
        for i, v in enumerate(node):
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                assert has_source, "no source for " + "/".join(path)
            _walk(v, has_source, path + [str(i)])


def test_every_number_has_source():
    for name in ("regulations", "materials", "insulation", "conditions", "presets"):
        _walk(D[name], False, [name])


def test_lambda_bands():
    g = _product("SOPRATHERM G")
    assert data.lambda_at(g, 70) == 0.027
    assert data.lambda_at(g, 75) == 0.025
    assert data.lambda_at(g, 80) == 0.025
    assert data.lambda_at(g, 150) == 0.024
    duo = _product("Rockwool RainScreen Duo Slab")  # the band changes at 80 mm (Review Focus 3)
    assert [data.lambda_at(duo, mm) for mm in (70, 75, 80, 81, 90)] == [0.034, 0.034, 0.034, 0.035, 0.035]
    flexi = _product("Rockwool Flexi")
    assert data.lambda_at(flexi, 120) == 0.038
    assert data.lambda_at(flexi, 140) == 0.035


def test_match_material():
    mats = D["materials"]["materials"]
    assert data.match_material("Brick, Common", mats)["name"] == "Brick, outer leaf"
    assert data.match_material("Plasterboard 12.5mm", mats)["name"] == "Plasterboard"
    assert data.match_material("Mystery Stuff", mats) is None
    assert data.match_material("Concrete Masonry Units - Aircrete", mats)["name"].startswith("Block, aircrete")


def test_products_for():
    found = data.products_for("pir", "cavity", D["insulation"])
    assert found[0]["name"] == "Thermaclass Cavity Wall 21", found[0]["name"]
    assert found[-1]["maker"] == "Generic"
    assert all(p["kind"] == "pir" for p in found)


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
