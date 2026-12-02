# -*- coding: utf-8 -*-
"""U-Value winter condensation check (Glaser at one condition) and mould risk. Run: py -3 tests/test_uvalue_condensation.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from uvalue import condensation, data  # noqa: E402

COND = data.load()["conditions"]


def L(name, kind, mm, lam=None, mu=None, sd=None):
    d = {"name": name, "kind": kind, "mm": mm, "lambda": lam, "bridge": None}
    if mu is not None:
        d["mu"] = mu
    if sd is not None:
        d["sd"] = sd
    return d


def test_saturation():
    assert abs(condensation.p_sat(0) - 610.5) < 5
    assert abs(condensation.p_sat(20) - 2337) < 5
    assert condensation.p_sat(-5) < condensation.p_sat(0)


def test_foil_pir_cavity_ok():
    layers = [L("Brick", "solid", 102.5, 0.77, mu=10), L("Cavity", "air_unvent", 50),
              L("PIR", "insulation", 90, 0.022, sd=60 * 0.09 + 2 * 50),
              L("Aircrete", "solid", 100, 0.11, mu=10), L("Plasterboard", "solid", 12.5, 0.21, mu=10)]
    r = condensation.check(layers, "wall", COND, 3)
    assert r["risk"] is False and r["at"] is None, r


def internal_wool(vcl):
    layers = [L("Brick", "solid", 215, 0.77, mu=10), L("Glass wool", "insulation", 100, 0.035, mu=1)]
    if vcl:
        layers.append(L("VCL", "solid", 0.25, 0.33, sd=50))
    layers.append(L("Plasterboard", "solid", 12.5, 0.21, mu=10))
    return layers


def test_internal_wool_no_vcl():
    r = condensation.check(internal_wool(False), "wall", COND, 3)
    assert r["risk"] is True, r
    assert r["at"] == "Brick / Glass wool", r


def test_internal_wool_with_vcl():
    r = condensation.check(internal_wool(True), "wall", COND, 3)
    assert r["risk"] is False, r


def test_mould():
    single_brick = [L("Brick", "solid", 102.5, 0.77, mu=10)]
    assert condensation.check(single_brick, "wall", COND, 3)["mould"] is True
    assert condensation.check(internal_wool(True), "wall", COND, 3)["mould"] is False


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
