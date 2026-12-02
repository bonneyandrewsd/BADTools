# -*- coding: utf-8 -*-
"""Remove by Mark: reading the box and matching. Run: py -3 tests/test_marks.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from transmittal import marks  # noqa: E402


def test_parse_splits_on_commas_and_trims():
    assert marks.parse(" NOT ISSUED,TEMP ") == ["NOT ISSUED", "TEMP"]


def test_parse_empty_means_nothing():
    assert marks.parse("") == []
    assert marks.parse(None) == []
    assert marks.parse(" , ,") == []


def test_parse_drops_repeats_ignoring_capitals():
    assert marks.parse("temp, TEMP, Temp") == ["temp"]


def test_is_marked_is_exact_but_ignores_capitals_and_spaces():
    wanted = marks.parse("NOT ISSUED, D1")
    assert marks.is_marked("not issued", wanted)
    assert marks.is_marked(" D1 ", wanted)
    assert not marks.is_marked("D10", wanted)  # never a partial match: door numbers
    assert not marks.is_marked("", wanted)
    assert not marks.is_marked(None, wanted)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("test_marks: ok")
