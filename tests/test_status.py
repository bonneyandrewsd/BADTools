# -*- coding: utf-8 -*-
"""Param's status labels use theme colour names. Run: py -3 tests/test_status.py"""
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from bonneytools import theme  # noqa: E402
from param import status  # noqa: E402  (plain Python: no Revit needed)


def test_label_colours_are_theme_keys():
    keys = set(theme.PALETTES["light"])
    bad = [colour for _label, colour in status.LABELS.values() if colour not in keys]
    assert not bad, bad


if __name__ == "__main__":
    try:
        test_label_colours_are_theme_keys()
        print("PASS test_label_colours_are_theme_keys")
    except Exception as ex:
        print("FAIL test_label_colours_are_theme_keys: {!r}".format(ex))
        sys.exit(1)
