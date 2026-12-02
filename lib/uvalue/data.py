# -*- coding: utf-8 -*-
"""Loads config/uvalue/*.json, the office data for U-Value (limits, materials, insulation, conventions)."""
from __future__ import division

import io
import json
import os

_EXT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
NAMES = ("regulations", "materials", "insulation", "conditions", "presets")


def load(root=None):
    folder = os.path.join(root or _EXT_ROOT, "config", "uvalue")
    out = {}
    for name in NAMES:
        with io.open(os.path.join(folder, name + ".json"), encoding="utf-8") as f:
            out[name] = json.load(f)
    return out


def lambda_at(product, thickness_mm):
    """λ of the band that covers this thickness: the first band whose max is at or above it (null = no max)."""
    for max_mm, lam in product["lambda"]:
        if max_mm is None or thickness_mm <= max_mm:
            return lam
    return product["lambda"][-1][1]


def match_material(name, materials):
    """The library material whose keyword appears in the Revit material name; longest keyword wins. None if none."""
    low = (name or u"").lower()
    best, best_len = None, 0
    for m in materials:
        for k in m["keywords"]:
            if k in low and len(k) > best_len:
                best, best_len = m, len(k)
    return best


def products_for(kind, application, insulation):
    """Products of that kind for that application (e.g. "cavity" matches cavity_full and cavity_partial),
    best λ first, then the generic ones of that kind."""
    def fits(p):
        return any(a == application or a.startswith(application + "_") for a in p["applications"])

    found = [p for p in insulation["products"] if p["kind"] == kind and fits(p)]
    found.sort(key=lambda p: min(lam for _, lam in p["lambda"]))
    return found + [g for g in insulation["generic"] if g["kind"] == kind]
