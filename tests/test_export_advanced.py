# -*- coding: utf-8 -*-
"""Export advanced settings: defaults, cleaning saved values, and the "Changed: ..." line.
Run: py -3 tests/test_export_advanced.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from sheetexport import advanced  # noqa: E402


def test_nothing_saved_means_todays_defaults():
    assert advanced.clean(None) == advanced.DEFAULTS
    assert advanced.summary(advanced.clean({})) == u"Standard settings"


def test_defaults_match_how_export_worked_before():
    d = advanced.DEFAULTS
    assert d["paper"] == "Default" and d["placement"] == "Center" and d["zoom"] == "FitToPage"
    assert d["vector_dpi"] == "DPI600" and d["raster"] == "High"
    assert d["hide_crop"] and d["hide_scope"] and d["hide_planes"] and d["hide_tags"] and not d["thin_halftone"]
    assert d["image_fit"] is False and d["dwg_xrefs"] is False


def test_clean_drops_unknown_values_and_keeps_good_ones():
    s = advanced.clean({"paper": "ISO_A1", "raster": "Nonsense", "zoom_percent": "75", "junk": 1})
    assert s["paper"] == "ISO_A1"
    assert s["raster"] == "High"          # not a Revit choice: back to the default
    assert s["zoom_percent"] == 75
    assert "junk" not in s


def test_clean_keeps_numbers_in_range():
    assert advanced.clean({"zoom_percent": 0})["zoom_percent"] == 10
    assert advanced.clean({"zoom_percent": "abc"})["zoom_percent"] == 100
    assert advanced.clean({"image_pixels": 99999})["image_pixels"] == 15000


def test_summary_lists_only_what_changed():
    s = advanced.clean({"paper": "ISO_A1", "zoom": "Zoom", "zoom_percent": 50, "hide_crop": False, "dwg_xrefs": True})
    assert advanced.summary(s) == u"Changed: A1 paper, zoom 50%, shows crop boundaries, DWG xrefs"


def test_summary_of_image_size():
    s = advanced.clean({"image_fit": True, "image_pixels": 3000, "image_direction": "Vertical"})
    assert advanced.summary(s) == u"Changed: images 3000 px high"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("test_export_advanced: ok")
