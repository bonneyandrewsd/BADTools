# -*- coding: utf-8 -*-
"""U-Value window logic without Revit: what the results panel says. Run: py -3 tests/test_uvalue_model.py"""
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from uvalue import data, model  # noqa: E402

LIB = data.load()
TODAY = datetime.date(2026, 12, 1)


def product(name):
    return [p for p in LIB["insulation"]["products"] + LIB["insulation"]["generic"] if p["name"] == name][0]


def cavity(pir_mm=90, plaster_lambda=0.21):
    return [
        {"name": "Brick", "kind": "solid", "mm": 102.5, "lambda": 0.77, "mu": 10, "masonry": True},
        {"name": "Cavity", "kind": "air_unvent", "mm": 50, "lambda": None},
        {"name": "PIR", "kind": "insulation", "mm": pir_mm, "lambda": 0.022},
        {"name": "Aircrete", "kind": "solid", "mm": 100, "lambda": 0.11, "mu": 10, "masonry": True},
        {"name": "Plasterboard", "kind": "solid", "mm": 12.5, "lambda": plaster_lambda, "mu": 10},
    ]


def settings(**kw):
    s = {"building": "dwelling", "work": "new", "height": "under_11", "regs": "auto", "sub": None}
    s.update(kw)
    return s


def run(layers=None, prod="SOPRATHERM CW4000", external=True, element="wall", **kw):
    return model.evaluate(layers or cavity(), 2, product(prod) if prod else None, element, settings(**kw),
                          LIB, TODAY, external)


def test_pass_and_could_use_less():
    r = run()
    assert r["u_text"] == "0.19" and r["pass"] is True, r
    assert r["verdict"] == u"✓  Meets 0.26"
    assert r["target_text"] == u"Wall, new dwelling · AD L 2021 Vol 1, Table 4.1"
    assert r["thick"][0] == "You could use less: 60 mm", r["thick"]
    assert r["edition"] == "2021"


def test_fail_needs_more():
    r = run(work="new_element")
    assert r["pass"] is False and r["verdict"] == u"✗  Doesn't meet 0.18"
    assert r["thick"][0] == "Needs more: at least 100 mm", r["thick"]


def test_fail_beyond_product_suggests_another():
    r = run(work="new_element", layers=cavity(90), prod="SOPRATHERM CW4000", building="dwelling", sub=None,
            regs="2021")
    assert r["thick"][0].startswith("Needs more")
    tight = model.evaluate(cavity(), 2, product("SOPRATHERM CW4000"), "wall", settings(), LIB, TODAY, True,
                           target_override=0.16)
    assert "CW4000 only goes up to 100 mm" in tight["thick"][1], tight["thick"]
    assert "Thermaclass Cavity Wall 21" in tight["thick"][1], tight["thick"]


def test_missing_lambda():
    r = run(layers=cavity(plaster_lambda=None))
    assert r["u"] is None and r["u_text"] == u"—" and r["missing"] == ["Plasterboard"], r


def test_zero_thickness_membrane_needs_no_lambda():
    layers = cavity()
    layers.insert(4, {"name": "Vapour Retarder", "kind": "solid", "mm": 0, "lambda": None})
    r = model.evaluate(layers, 2, product("SOPRATHERM CW4000"), "wall", settings(), LIB, TODAY, True)
    assert r["missing"] == [] and r["u"] is not None, r["missing"]
    assert data.match_material("Vapour Retarder", LIB["materials"]["materials"])["name"].startswith("Vapour control")


def test_fire_and_condensation_lines():
    r = run(height="11_18")
    assert r["fire"][0] == "warn"
    assert r["cond"][0] is True and r["cond"][1] == "No condensation risk"


def test_fixings_note():
    roof = [{"name": "Deck", "kind": "solid", "mm": 18, "lambda": 0.13, "mu": 200},
            {"name": "PIR", "kind": "insulation", "mm": 120, "lambda": 0.024}]
    roof.insert(0, {"name": "Membrane", "kind": "solid", "mm": 2, "lambda": 0.23, "sd": 100})
    r = model.evaluate(roof, 1 + 1, product("SOPRATHERM G"), "roof", settings(building="other", sub="roof_flat"),
                       LIB, TODAY, False)
    assert any("fixings not included" in n for n in r["notes"]), r["notes"]


def test_renovation_note():
    r = run(work="renovated")
    assert any("0.70" in n for n in r["notes"]), r["notes"]
    assert r["target_text"].startswith("Wall (cavity)"), r["target_text"]


def test_presets_build_and_evaluate():
    for preset in LIB["presets"]["presets"]:
        layers, i = model.preset_layers(preset, LIB)
        assert i is not None and layers[i].get("insulation"), preset["name"]
        kind = "pir" if preset["element"] != "floor" else "glass_wool"
        generic = [g for g in LIB["insulation"]["generic"] if g["kind"] == kind][0]
        r = model.evaluate(layers, i, generic, preset["element"], settings(sub="roof_pitched"), LIB, TODAY, False)
        assert r["u"] is not None and 0.05 < r["u"] < 1.0, (preset["name"], r["missing"], r["u"])


def test_sub_needed():
    r = model.evaluate(cavity(), 2, product("SOPRATHERM CW4000"), "roof", settings(building="other"),
                       LIB, TODAY, False)
    assert r["sub_needed"] == ["roof_flat", "roof_pitched"] and r["u"] is not None and r["pass"] is None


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
