# -*- coding: utf-8 -*-
"""Single winter condensation check (Glaser method at one condition) and inside-surface mould risk.

Owner-approved simplification of BS EN ISO 13788: one winter condition from conditions.json instead of
twelve months, so it answers "is there a risk, and where?" but not "does it dry out?".
Vapour resistance per layer: layer["sd"] (m, e.g. membranes, or core plus foil facings) else mu x thickness.
"""
from __future__ import division

import math

from uvalue import calc

AIR = ("air_unvent", "air_slight", "air_vent", "roof_space", "lining_dabs", "lining_battens")


def p_sat(c):
    """Saturation vapour pressure (Pa) at c degrees C (BS EN ISO 13788 Annex E)."""
    if c >= 0:
        return 610.5 * math.exp(17.269 * c / (237.3 + c))
    return 610.5 * math.exp(21.875 * c / (265.5 + c))


def _sd(layer):
    if layer["kind"] in AIR:
        return 0.0
    if layer.get("sd") is not None:
        return layer["sd"]
    return (layer.get("mu") or 1) * (layer.get("mm") or 0) / 1000


def check(layers, element, cond, humidity_class):
    """{"risk": bool, "at": "Outer layer / Inner layer" or None, "frsi": float, "mould": bool}."""
    c = cond["condensation"]
    u = calc.u_value(layers, element, cond)
    start = 0
    for i, layer in enumerate(layers):
        if layer["kind"] == "air_vent":
            start = i + 1
    used = layers[start:]
    rows = u["rows"][start:]
    rse = cond["surfaces"]["rsi"][element] if start else cond["surfaces"]["rse"]
    rsi = cond["surfaces"]["rsi"][element]

    te, ti = c["outside_c"], c["inside_c"]
    pe = c["outside_rh"] * p_sat(te)
    pi = pe + c["class_excess_pa"][str(humidity_class)]
    r_sum = rse + sum(rows) + rsi
    sds = [_sd(layer) for layer in used]
    sd_sum = sum(sds) or 1e-9

    at = None
    r_cum, sd_cum = rse, 0.0
    for i in range(len(used) - 1):  # interfaces between neighbouring layers, outside to inside
        r_cum += rows[i]
        sd_cum += sds[i]
        temp = te + (ti - te) * r_cum / r_sum
        p = pe + (pi - pe) * sd_cum / sd_sum
        if p > p_sat(temp):
            at = u"{} / {}".format(used[i]["name"], used[i + 1]["name"])
            break

    frsi = 1 - u["u"] * c["frsi_rsi"]  # BRE IP1/06 / BS EN ISO 13788: Rsi 0.25 for surface humidity
    return {"risk": at is not None, "at": at, "frsi": frsi, "mould": frsi < c["frsi_min"]}
