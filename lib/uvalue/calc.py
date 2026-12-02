# -*- coding: utf-8 -*-
"""U-value by BS EN ISO 6946 as applied by BRE BR 443 (2019), and the insulation thickness finder.

Layers are listed outside to inside. A layer is a dict:
  name, kind, mm, lambda (W/mK), bridge ({"fraction", "lambda"} or None), optional air_gap_level (0/1/2).
Kinds: solid, insulation, between_timber, air_unvent, air_slight, air_vent, roof_space, lining_dabs, lining_battens.
Element: wall, roof (heat flow up; ceilings too) or floor (heat flow down).
"""
from __future__ import division

import itertools

GAP_KINDS = ("insulation", "between_timber")  # layers that get the BR 443 4.8.1 air-gap correction


TIMBER_DEFAULT = {"wall": "wall_fraction", "roof": "ceiling_joist_fraction", "floor": "floor_joist_fraction"}


def _paths(layer, cond, element):
    """[(fraction, R)] across one layer: one path, or two for a bridged layer."""
    kind, mm = layer["kind"], layer.get("mm") or 0
    air, timber = cond["air_layers"], cond["timber"]
    if kind == "air_unvent":
        main = air["unventilated"] if mm else 0.0
    elif kind == "air_slight":
        main = air["unventilated"] * air["slight_factor"] if mm else 0.0
    elif kind == "roof_space":
        main = cond["roof_space"]["r"]
    elif kind == "lining_dabs":
        main = air["lining_15mm"]
    elif kind == "lining_battens":
        main = air["lining_22mm"]
    else:
        main = mm / 1000 / layer["lambda"] if mm else 0.0
    bridge = layer.get("bridge")
    if kind == "lining_dabs" and not bridge:
        bridge = {"fraction": timber["dabs_fraction"], "lambda": timber["dabs_lambda"]}
    if kind == "lining_battens" and not bridge:
        bridge = {"fraction": timber["batten_600"], "lambda": timber["lambda"]}
    if kind == "between_timber" and not bridge:
        bridge = {"fraction": timber[TIMBER_DEFAULT[element]], "lambda": timber["lambda"]}  # BR 443 4.4-4.5
    if not bridge or not mm:
        return [(1.0, main)]
    f = bridge["fraction"]
    return [(1.0 - f, main), (f, mm / 1000 / bridge["lambda"])]


def _equivalent(paths):
    """Lower-limit resistance of one layer: its paths in parallel (fraction-weighted conductance)."""
    if len(paths) == 1:
        return paths[0][1]
    return 1.0 / sum(f / r for f, r in paths)


def u_value(layers, element, cond):
    """{"rows": R per layer, "r_upper", "r_lower", "r_total", "u0", "du", "u"} (resistances m2K/W, U W/m2K)."""
    rsi = cond["surfaces"]["rsi"][element]
    rse = cond["surfaces"]["rse"]
    start = 0
    for i, layer in enumerate(layers):
        if layer["kind"] == "air_vent":  # BR 443 4.7.3: layers outside a well-ventilated gap don't count
            start, rse = i + 1, rsi
    used = layers[start:]
    paths = [_paths(layer, cond, element) for layer in used]
    rows = [0.0] * start + [_equivalent(p) for p in paths]

    r_lower = rse + rsi + sum(rows)
    if all(len(p) == 1 for p in paths):
        r_upper = r_total = r_lower
    else:  # BS EN ISO 6946 combined method: every combination of paths through the bridged layers
        conductance = 0.0
        for combo in itertools.product(*paths):
            frac, r = 1.0, rse + rsi
            for f, rp in combo:
                frac *= f
                r += rp
            conductance += frac / r
        r_upper = 1.0 / conductance
        r_total = (r_upper + r_lower) / 2
    u0 = 1.0 / r_total

    corr = cond["corrections"]
    du = 0.0
    if element != "floor":  # convection is suppressed with heat flowing down (BR 443 4.8.1)
        for layer, r1 in zip(used, rows[start:]):
            if layer["kind"] in GAP_KINDS:
                level = layer.get("air_gap_level", 1)
                du += corr["air_gap_level_{}".format(level)] * (r1 / r_total) ** 2
    if du < corr["ignore_below"] * u0:
        du = 0.0
    return {"rows": rows, "r_upper": r_upper, "r_lower": r_lower, "r_total": r_total,
            "u0": u0, "du": du, "u": u0 + du}


def passes(u, target):
    """U is quoted and checked to 2 decimal places, as calculations are reported."""
    return round(u, 2) <= target + 1e-9


def find_thickness(layers, i, element, cond, target, sizes, lam):
    """Thickness advice for insulation layer i. lam(mm) gives the product's λ at that thickness.
    needed: smallest size that passes when the current one fails (None if none does);
    less: smallest passing size below the current one when it passes; max_u: U at the largest size."""
    if i is None or not sizes:
        return {"needed": None, "less": None, "max_u": None}

    def u_at(mm):
        trial = [dict(layer) for layer in layers]
        trial[i]["mm"], trial[i]["lambda"] = mm, lam(mm)
        return u_value(trial, element, cond)["u"]

    sizes = sorted(sizes)
    ok = [mm for mm in sizes if passes(u_at(mm), target)]
    current_ok = passes(u_value(layers, element, cond)["u"], target)
    current = layers[i].get("mm") or 0
    return {
        "needed": None if current_ok or not ok else ok[0],
        "less": ok[0] if current_ok and ok and ok[0] < current else None,
        "max_u": u_at(sizes[-1]),
    }
