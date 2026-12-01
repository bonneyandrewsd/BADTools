# -*- coding: utf-8 -*-
"""U-Value calculation (BS EN ISO 6946 via BR 443) and thickness finder. Run: py -3 tests/test_uvalue_calc.py

Expected values were worked by hand and checked in CPython on 2026-12-01 (see the plan, Task 2).
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from uvalue import calc, data  # noqa: E402

COND = data.load()["conditions"]
CW4000 = [40, 50, 60, 70, 75, 80, 85, 100]


def L(name, kind, mm=0, lam=None, **kw):
    d = {"name": name, "kind": kind, "mm": mm, "lambda": lam, "bridge": None, "source": "test"}
    d.update(kw)
    return d


def cavity_wall(pir_mm=90):
    return [L("Brick", "solid", 102.5, 0.77), L("Cavity", "air_unvent", 50),
            L("PIR", "insulation", pir_mm, 0.022), L("Aircrete", "solid", 100, 0.11),
            L("Plasterboard", "solid", 12.5, 0.21)]


def near(a, b, tol=0.0005):
    assert abs(a - b) <= tol, (a, b)


def test_unbridged_wall():
    r = calc.u_value(cavity_wall(), "wall", COND)
    near(r["r_total"], 5.5426)
    near(r["u0"], 0.1804)
    near(r["du"], 0.0054)
    near(r["u"], 0.1859)
    assert len(r["rows"]) == 5


def test_timber_frame_combined():
    layers = [L("Brick", "solid", 102.5, 0.77), L("Cavity", "air_slight", 50), L("OSB", "solid", 9, 0.13),
              L("Wool between studs", "between_timber", 140, 0.032, bridge={"fraction": 0.15, "lambda": 0.13},
                air_gap_level=0),
              L("Plasterboard", "solid", 12.5, 0.21)]
    r = calc.u_value(layers, "wall", COND)
    near(r["r_upper"], 3.7397)
    near(r["r_lower"], 3.5197)
    near(r["r_total"], 3.6297)
    near(r["u"], 0.2755)
    assert r["du"] == 0


def test_timber_fraction_by_element():
    def between(element, fraction):
        bridge = {"fraction": fraction, "lambda": 0.13} if fraction else None
        layers = [L("Wool", "between_timber", 150, 0.04, bridge=bridge, air_gap_level=0), L("Board", "solid", 12.5, 0.21)]
        return calc.u_value(layers, element, COND)["u"]
    near(between("roof", None), between("roof", 0.128), 1e-12)   # BR 443 4.5.1 ceiling joists
    near(between("floor", None), between("floor", 0.108), 1e-12)  # BR 443 4.5.3 floor joists
    near(between("wall", None), between("wall", 0.15), 1e-12)     # BR 443 4.4.1 timber frame


def test_roof_and_floor_surfaces():
    one = [L("Board", "solid", 100, 0.1)]
    near(calc.u_value(one, "wall", COND)["r_total"], 0.04 + 1.0 + 0.13, 1e-9)
    near(calc.u_value(one, "roof", COND)["r_total"], 0.04 + 1.0 + 0.10, 1e-9)
    near(calc.u_value(one, "floor", COND)["r_total"], 0.04 + 1.0 + 0.17, 1e-9)


def test_vent_layer_cuts_outside():
    layers = [L("Tile hanging", "solid", 15, 1.0), L("Battens void", "air_vent", 25), L("Board", "solid", 100, 0.1)]
    r = calc.u_value(layers, "wall", COND)
    near(r["r_total"], 0.13 + 1.0 + 0.13, 1e-9)
    assert r["rows"][0] == 0 and r["rows"][1] == 0


def test_du_under_3_percent_dropped():
    layers = [L("Brick", "solid", 215, 0.77), L("PIR", "insulation", 25, 0.022)]
    r = calc.u_value(layers, "wall", COND)
    assert r["du"] == 0 and r["u"] == r["u0"]


def test_find_thickness():
    lam = lambda mm: 0.022  # noqa: E731
    expected = [0.3058, 0.2685, 0.2393, 0.2158, 0.2057, 0.1965, 0.1881, 0.1725]
    for mm, u in zip(CW4000, expected):
        near(calc.u_value(cavity_wall(mm), "wall", COND)["u"], u)
    f = calc.find_thickness(cavity_wall(90), 2, "wall", COND, 0.26, CW4000, lam)
    assert f["less"] == 60 and f["needed"] is None, f
    f = calc.find_thickness(cavity_wall(90), 2, "wall", COND, 0.18, CW4000, lam)
    assert f["needed"] == 100 and f["less"] is None, f
    f = calc.find_thickness(cavity_wall(90), 2, "wall", COND, 0.15, CW4000, lam)
    assert f["needed"] is None
    near(f["max_u"], 0.1725)


def test_no_insulation_layer():
    layers = [L("Brick", "solid", 215, 0.77)]
    assert calc.find_thickness(layers, None, "wall", COND, 0.26, CW4000, lambda mm: 0.022) == \
        {"needed": None, "less": None, "max_u": None}
    r = calc.u_value(layers, "wall", COND)
    near(r["u"], 1 / (0.04 + 0.215 / 0.77 + 0.13))


def test_zero_thickness_layer():
    r = calc.u_value(cavity_wall(0), "wall", COND)
    assert r["u"] > 0.3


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
