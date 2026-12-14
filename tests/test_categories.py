# -*- coding: utf-8 -*-
"""Remove by category: the fixed list, and the window's wiring. Run: py -3 tests/test_categories.py"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from transmittal import categories  # noqa: E402


def _read(name):
    with io.open(os.path.join(ROOT, "lib", "transmittal", name), encoding="utf-8") as f:
        return f.read()


def test_list_is_sorted_without_repeats():
    labels = [label for label, _ in categories.CATEGORIES]
    assert labels == sorted(set(labels))
    assert len(set(ost for _, ost in categories.CATEGORIES)) == len(labels)


def test_list_never_offers_what_the_transmittal_needs():
    for ost in ("OST_Levels", "OST_Grids", "OST_Views", "OST_Sheets", "OST_ProjectInformation", "OST_RvtLinks"):
        assert ost not in [o for _, o in categories.CATEGORIES]


def test_every_window_handler_exists():
    # pyRevit binds handlers by name: a missing one stops the window opening.
    handlers = set(re.findall(r'\s(?:Click|SelectionChanged|TextChanged)="(\w+)"', _read("TransmittalDialog.xaml")))
    defined = set(re.findall(r"^    def (\w+)\(self", _read("dialog.py"), re.M))
    assert "choose_categories" in handlers
    assert not handlers - defined, "missing: " + ", ".join(sorted(handlers - defined))


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("test_categories: ok")
