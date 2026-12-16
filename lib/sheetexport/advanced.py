# -*- coding: utf-8 -*-
"""Advanced output settings: the values, their labels, and the "Changed: ..." line. No Revit here.

Values are Revit enum names (outputs.py turns them into enums), so a saved set stays readable. The defaults are
exactly how Export worked before these settings existed: change nothing, get the same files.
"""

# (value, label) lists for the drop-downs. The first is never assumed to be the default.
PAPER = [("Default", u"Each sheet's own size")] + [("ISO_A{}".format(n), u"A{}".format(n)) for n in range(5)] + [
    ("ISO_B{}".format(n), u"B{}".format(n)) for n in range(1, 5)] + [
    ("ANSI_{}".format(c), u"ANSI {}".format(c)) for c in "ABCDE"] + [
    ("ARCH_{}".format(c), u"ARCH {}".format(c)) for c in ("A", "B", "C", "D", "E", "E1", "E2", "E3")]
ORIENTATION = [("Auto", u"Automatic"), ("Landscape", u"Landscape"), ("Portrait", u"Portrait")]
VECTOR = [("DPI{}".format(n), u"Vector {} dpi".format(n)) for n in (72, 144, 300, 600, 1200, 2400, 3600, 4000)]
RASTER = [("Low", u"Raster: low (72)"), ("Medium", u"Raster: medium (150)"), ("High", u"Raster: high (300)"),
          ("Presentation", u"Raster: presentation (600)")]
DIRECTION = [("Horizontal", u"wide"), ("Vertical", u"high")]
DWG_VERSION = [("Default", u"Newest"), ("R2018", u"2018"), ("R2013", u"2013"), ("R2010", u"2010"), ("R2007", u"2007")]

_CHOICES = {"paper": PAPER, "orientation": ORIENTATION, "placement": [("Center", u""), ("LowerLeft", u"")],
            "zoom": [("FitToPage", u""), ("Zoom", u"")], "vector_dpi": VECTOR, "raster": RASTER,
            "image_direction": DIRECTION, "dwg_version": DWG_VERSION}
_RANGES = {"zoom_percent": (10, 1000), "image_pixels": (64, 15000)}

KEYS = ["paper", "orientation", "placement", "zoom", "zoom_percent", "vector_dpi", "raster",
        "hide_crop", "hide_scope", "hide_planes", "hide_tags", "thin_halftone",
        "image_fit", "image_pixels", "image_direction", "dwg_version", "dwg_shared", "dwg_xrefs"]
DEFAULTS = {"paper": "Default", "orientation": "Auto", "placement": "Center", "zoom": "FitToPage",
            "zoom_percent": 100, "vector_dpi": "DPI600", "raster": "High",
            "hide_crop": True, "hide_scope": True, "hide_planes": True, "hide_tags": True, "thin_halftone": False,
            "image_fit": False, "image_pixels": 4000, "image_direction": "Horizontal",
            "dwg_version": "Default", "dwg_shared": False, "dwg_xrefs": False}


def label(choices, value):
    return dict(choices).get(value, value)


def clean(saved):
    """Saved settings (from an export set, may be old, partial or hand-edited) -> a full, valid set."""
    saved = saved if isinstance(saved, dict) else {}
    out = dict(DEFAULTS)
    for key in KEYS:
        if key not in saved:
            continue
        value, default = saved[key], DEFAULTS[key]
        if key in _CHOICES:
            out[key] = value if value in dict(_CHOICES[key]) else default
        elif key in _RANGES:
            lo, hi = _RANGES[key]
            try:
                out[key] = min(hi, max(lo, int(value)))
            except (TypeError, ValueError):
                out[key] = default
        else:
            out[key] = bool(value)
    return out


def changes(s):
    """Short words for each setting that differs from the defaults, in window order."""
    d, out = DEFAULTS, []
    if s["paper"] != d["paper"]:
        out.append(u"{} paper".format(label(PAPER, s["paper"])))
    if s["orientation"] != d["orientation"]:
        out.append(label(ORIENTATION, s["orientation"]).lower())
    if s["placement"] != d["placement"]:
        out.append(u"bottom-left corner")
    if s["zoom"] != d["zoom"]:
        out.append(u"zoom {}%".format(s["zoom_percent"]))
    if s["vector_dpi"] != d["vector_dpi"]:
        out.append(label(VECTOR, s["vector_dpi"]).lower())
    if s["raster"] != d["raster"]:
        out.append(label(RASTER, s["raster"]).lower())
    for key, shown in (("hide_crop", u"crop boundaries"), ("hide_scope", u"scope boxes"),
                       ("hide_planes", u"reference planes"), ("hide_tags", u"unreferenced tags")):
        if s[key] != d[key]:
            out.append((u"hides " if s[key] else u"shows ") + shown)
    if s["thin_halftone"] != d["thin_halftone"]:
        out.append(u"halftone as thin lines")
    if s["image_fit"]:
        out.append(u"images {} px {}".format(s["image_pixels"], label(DIRECTION, s["image_direction"])))
    if s["dwg_version"] != d["dwg_version"]:
        out.append(u"DWG {}".format(label(DWG_VERSION, s["dwg_version"])))
    if s["dwg_shared"]:
        out.append(u"DWG shared coordinates")
    if s["dwg_xrefs"]:
        out.append(u"DWG xrefs")
    return out


def summary(s):
    words = changes(s)
    return u"Changed: " + u", ".join(words) if words else u"Standard settings"
