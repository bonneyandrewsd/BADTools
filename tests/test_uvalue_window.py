# -*- coding: utf-8 -*-
"""U-Value window wiring, checked without Revit. Run: py -3 tests/test_uvalue_window.py

pyRevit binds XAML event handlers by name: a handler the class lacks makes the window fail to open.
IronPython converts only the literal 0 to an enum: `.VerticalAlignment = 1` crashes at runtime.
"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
XAML = os.path.join(ROOT, "lib", "uvalue", "UValueWindow.xaml")
DIALOG = os.path.join(ROOT, "lib", "uvalue", "dialog.py")


def _read(p):
    with io.open(p, encoding="utf-8") as f:
        return f.read()


def test_every_xaml_handler_exists():
    handlers = set(re.findall(r'\s(?:Click|Checked|Unchecked|SelectionChanged|TextChanged)="(\w+)"', _read(XAML)))
    defined = set(re.findall(r"^    def (\w+)\(self, sender, args\)", _read(DIALOG), re.M))
    missing = sorted(handlers - defined)
    assert not missing, "XAML handlers missing in dialog.py: " + ", ".join(missing)


def test_no_numbers_assigned_to_enum_properties():
    bad = re.findall(r"\.(VerticalAlignment|HorizontalAlignment|Orientation|Visibility|TextAlignment)\s*=\s*\d",
                     _read(DIALOG))
    assert not bad, "numbers assigned to enum properties: " + ", ".join(bad)


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("PASS " + name)
            except Exception as ex:
                print("FAIL {}: {!r}".format(name, ex))
                failed += 1
    sys.exit(1 if failed else 0)
