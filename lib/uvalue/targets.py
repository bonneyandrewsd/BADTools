# -*- coding: utf-8 -*-
"""Which Approved Document L limit applies. Data in config/uvalue/regulations.json.

building: dwelling (Volume 1) | residential | other (both Volume 2)
work:     new | new_element | renovated
element:  wall | roof | floor; sub: a more specific key when the table splits it (wall_cavity, roof_flat, ...).
"""
from __future__ import division


def _table(regs, edition, building, work):
    vol = "vol1" if building == "dwelling" else "vol2"
    return regs["editions"][edition][vol][work]


def edition_for(today, regs):
    """The edition by date (before 24 March 2027: 2021). The legal answer depends on when plans were deposited."""
    return "2026" if today.isoformat() >= regs["start_2026"] else "2021"


def needs_sub(regs, edition, building, work, element):
    """The sub-cases to choose from when the table has no plain entry for this element, else []."""
    table = _table(regs, edition, building, work)
    if element in table:
        return []
    return sorted(k for k in table if k.startswith(element + "_"))


def target(regs, edition, building, work, element, sub=None):
    """{"u": the limit to meet, "threshold": for renovations else None, "ref": "AD L 2021 Vol 1, Table 4.1"}."""
    table = _table(regs, edition, building, work)
    lim = table[sub or element]
    if work == "renovated":
        return {"u": lim["improved"], "threshold": lim["threshold"], "ref": table["ref"]}
    return {"u": lim["u"], "threshold": None, "ref": table["ref"]}


def wall_kind(layers):
    """wall_cavity when insulation sits between two masonry layers, else wall_int_ext (Table 4.3 / 3.3 / 3.2 rows)."""
    for i, layer in enumerate(layers):
        if layer["kind"] in ("insulation", "between_timber"):
            before = any(l.get("masonry") for l in layers[:i])
            after = any(l.get("masonry") for l in layers[i + 1:])
            if before and after:
                return "wall_cavity"
    return "wall_int_ext"
