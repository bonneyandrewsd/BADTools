# -*- coding: utf-8 -*-
"""What the U-Value window shows, from its inputs. Plain Python (tests/test_uvalue_model.py); dialog.py draws it.

evaluate() takes the layer list (outside to inside), which layer is the insulation, the chosen product and the
settings strip, and returns ready-to-show numbers and sentences.
"""
from __future__ import division

from uvalue import calc, condensation, data, fire, targets

AIR = condensation.AIR
SUB_LABELS = {
    "wall_cavity": u"Wall (cavity)", "wall_int_ext": u"Wall (internal/external insulation)",
    "roof_flat": u"Roof (flat)", "roof_pitched": u"Roof (pitched)",
    "roof_ceiling": u"Roof (pitched, insulated at ceiling)", "roof_rafters": u"Roof (pitched, at rafters)",
}
WORK = {"new": u"new {}", "new_element": u"new element in existing {}", "renovated": u"renovated {}"}
BUILDING = {"dwelling": u"dwelling", "residential": u"residential building", "other": u"building"}


def fmt(u):
    return u"{:.2f}".format(u)


def apply_product(layer, product):
    """The insulation layer with the product's λ (for its thickness) and vapour resistance."""
    out = dict(layer)
    if product is not None:
        mm = out.get("mm") or 0
        out["lambda"] = data.lambda_at(product, mm)
        out["sd"] = (product.get("mu") or 1) * mm / 1000 + 2 * (product.get("facing_sd") or 0)
        out["source"] = product["maker"]
    return out


def application(element, layers, i, sub):
    """Which product applications fit this layer (for the product list)."""
    if element == "wall":
        if layers[i]["kind"] == "between_timber":
            return ["frame"]
        return ["cavity"] if targets.wall_kind(layers) == "wall_cavity" else ["lining", "rainscreen", "frame"]
    if element == "roof":
        if sub == "roof_flat":
            return ["flat_roof"]
        return ["loft"] if sub == "roof_ceiling" else ["roof_pitched", "loft", "flat_roof"]
    return ["floor"]


def products(kind, apps, lib):
    """Products of that kind for any of these applications, best λ first, generic ones last (no repeats)."""
    seen, out = set(), []
    for app in apps:
        for p in data.products_for(kind, app, lib["insulation"]):
            if p["name"] not in seen:
                seen.add(p["name"])
                out.append(p)
    out.sort(key=lambda p: (p["maker"] == "Generic", min(lam for _, lam in p["lambda"])))
    return out


def preset_layers(preset, lib):
    """(layers, insulation index) for a starter build-up from presets.json."""
    mats = dict((m["name"], m) for m in lib["materials"]["materials"])
    layers, ins = [], None
    for n, p in enumerate(preset["layers"]):
        layer = {"name": p["name"], "kind": p["kind"], "mm": p["mm"], "lambda": p.get("material_lambda"),
                 "bridge": p.get("bridge"), "insulation": p.get("insulation", False), "source": u"Starter"}
        m = mats.get(p.get("material"))
        if m:
            layer.update({"lambda": m["lambda"], "mu": m.get("mu"), "sd": m.get("sd"), "source": u"Library",
                          "masonry": any(w in m["name"].lower() for w in ("brick", "block", "stone"))})
        if p.get("insulation"):
            ins = n
        layers.append(layer)
    return layers, ins


def _sizes(product, lib):
    return (product or {}).get("sizes") or lib["conditions"]["sizes"]["generic_mm"]


def _thickness(layers, i, element, lib, target, product, apps):
    """(headline, detail) about the insulation thickness."""
    cond = lib["conditions"]
    if i is None:
        return u"No insulation layer to size.", u""
    lam = (lambda mm: data.lambda_at(product, mm)) if product else (lambda mm: layers[i]["lambda"])
    f = calc.find_thickness(layers, i, element, cond, target, _sizes(product, lib), lam)

    def u_at(mm, p):
        trial = [dict(l) for l in layers]
        trial[i] = apply_product(dict(trial[i], mm=mm), p)
        return calc.u_value(trial, element, cond)["u"]

    if f["less"]:
        return (u"You could use less: {} mm".format(f["less"]),
                u" gives U = {} and still meets {}.".format(fmt(u_at(f["less"], product)), fmt(target)))
    if f["needed"]:
        return (u"Needs more: at least {} mm".format(f["needed"]),
                u" (U = {}).".format(fmt(u_at(f["needed"], product))))
    if calc.passes(calc.u_value(layers, element, cond)["u"], target):
        return u"This thickness is the smallest size that meets {}.".format(fmt(target)), u""
    biggest = max(_sizes(product, lib))
    detail = u" {} only goes up to {} mm (U = {}).".format(
        product["name"] if product else u"This layer", biggest, fmt(f["max_u"]))
    if product:
        for other in products(product["kind"], apps, lib):
            if other["name"] == product["name"]:
                continue
            g = calc.find_thickness(layers, i, element, cond, target, _sizes(other, lib),
                                    lambda mm, o=other: data.lambda_at(o, mm))
            mm = g["needed"] or g["less"] or (layers[i]["mm"] if calc.passes(
                u_at(layers[i]["mm"], other), target) else None)
            if mm:
                detail += u" {} at {} mm gives U = {}.".format(other["name"], mm, fmt(u_at(mm, other)))
                break
        else:
            detail += u" Add insulation elsewhere in the build-up."
    return u"Needs more than this product can give.", detail


def evaluate(layers, i, product, element, settings, lib, today, external, target_override=None):
    """Everything the results panel shows. layers: outside to inside; i: insulation layer index or None."""
    cond, regs = lib["conditions"], lib["regulations"]
    layers = [dict(l) for l in layers]
    if i is not None:
        layers[i] = apply_product(layers[i], product)
    out = {"u": None, "u_text": u"—", "pass": None, "verdict": u"", "target_text": u"", "thick": (u"", u""),
           "cond": (True, u"", u""), "fire": ("info", u"", u""), "notes": [], "details": u"", "sub_needed": [],
           "missing": [l["name"] for l in layers
                       if l["kind"] not in AIR and not l.get("lambda") and (l.get("mm") or 0) > 0]}

    edition = targets.edition_for(today, regs) if settings["regs"] == "auto" else settings["regs"]
    out["edition"] = edition
    building, work = settings["building"], settings["work"]
    sub = settings.get("sub")
    options = targets.needs_sub(regs, edition, building, work, element)
    if not options:
        sub = None  # a remembered choice (e.g. roof_flat) that doesn't apply to this element or table
    elif sub not in options:
        sub = targets.wall_kind(layers) if all(o.startswith("wall_") for o in options) else None
    out["sub_needed"] = options if options and not sub else []

    if product is not None:
        if product.get("fixings"):
            out["notes"].append(u"Brackets/fixings not included: the real U will be higher. "
                                u"Use the manufacturer's calculation before finalising.")
        out["fire"] = fire.line(product["euroclass"], settings["height"], building, external)

    if out["missing"]:
        out["verdict"] = u"Enter λ for: " + u", ".join(out["missing"])
        return out

    r = calc.u_value(layers, element, cond)
    out["u"] = r["u"]
    out["rows"] = r["rows"]
    out["u_text"] = fmt(r["u"])
    out["details"] = _details(layers, r)
    c = condensation.check(layers, element, cond,
                           cond["condensation"]["class_for_building"][building])
    if c["risk"]:
        out["cond"] = (False, u"Condensation risk at {}".format(c["at"]),
                       u" in winter. Add a vapour control layer on the warm side of the insulation.")
    else:
        out["cond"] = (True, u"No condensation risk",
                       u" at UK winter conditions (0 °C outside, {} humidity inside).".format(BUILDING[building]))
    if c["mould"]:
        out["notes"].append(u"Mould risk on the inside surface (fRsi {:.2f}, below 0.75).".format(c["frsi"]))

    if out["sub_needed"]:
        out["verdict"] = u"Choose the roof type to see the limit."
        return out
    t = targets.target(regs, edition, building, work, element, sub)
    goal = target_override or t["u"]
    out["pass"] = calc.passes(r["u"], goal)
    out["verdict"] = (u"✓  Meets " if out["pass"] else u"✗  Doesn't meet ") + fmt(goal)
    label = SUB_LABELS.get(sub, element.capitalize())
    out["target_text"] = u"{}, {} · {}".format(label, WORK[work].format(BUILDING[building]), t["ref"])
    if t["threshold"]:
        out["notes"].append(u"Renovation: if the existing element is worse than {}, upgrade it to at least {}."
                            .format(fmt(t["threshold"]), fmt(t["u"])))
    out["thick"] = _thickness(layers, i, element, lib, goal, product,
                              application(element, layers, i, sub) if i is not None else [])
    return out


def _details(layers, r):
    lines = [u"{:<34} R = {:.3f} m²K/W".format(l["name"][:34], rr) for l, rr in zip(layers, r["rows"])]
    if r["r_upper"] != r["r_lower"]:
        lines.append(u"Bridged layers (BS EN ISO 6946 combined method): upper {:.3f}, lower {:.3f}, mean {:.3f}"
                     .format(r["r_upper"], r["r_lower"], r["r_total"]))
    lines.append(u"Total R (with surfaces) {:.3f}  ·  U = {:.4f}  +  ΔU air gaps {:.4f}  =  {:.4f} W/m²K"
                 .format(r["r_total"], r["u0"], r["du"], r["u"]))
    return u"\n".join(lines)
