# -*- coding: utf-8 -*-
"""Resizable list columns: the width maths. Run: py -3 tests/test_columns.py"""
import os
import sys
import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))
# columns.py imports WPF at the top; the maths under test doesn't need it.
for name in ("System", "System.Windows", "System.Windows.Controls", "System.Windows.Controls.Primitives"):
    sys.modules.setdefault(name, types.ModuleType(name))
for mod, names_ in (("System.Windows", ("GridLength", "GridUnitType")),
                    ("System.Windows.Controls", ("ColumnDefinition", "Grid")),
                    ("System.Windows.Controls.Primitives", ("Thumb",))):
    for n in names_:
        setattr(sys.modules[mod], n, None)

from bonneytools.columns import MIN_WIDTH, resized  # noqa: E402


def test_dragging_a_column_widens_only_that_column():
    assert resized([26, 120, None, 90], 1, 40) == [26, 160, None, 90]


def test_a_column_never_gets_narrower_than_the_minimum():
    assert resized([26, 120, None, 90], 1, -500) == [26, MIN_WIDTH, None, 90]


def test_dragging_the_fill_column_moves_the_next_one():
    # widening the Name column (fill) by 30 takes 30 from the column after it
    assert resized([26, 120, None, 90], 2, 30) == [26, 120, None, 60]


def test_a_line_right_of_the_fill_column_follows_the_mouse():
    # Sheets: [tick, Number, Name (fill), Sheet set, Rev, Size]. The line between Sheet set and Rev, dragged
    # right 40: Sheet set gets wider and Rev narrower, so the line moves right with the mouse.
    assert resized([26, 120, None, 90, 80, 40], 3, 40) == [26, 120, None, 130, 40, 40]


def test_a_line_right_of_the_fill_column_stops_at_the_minimum():
    assert resized([26, 120, None, 90, 80, 40], 3, 500) == [26, 120, None, 90 + 80 - MIN_WIDTH, MIN_WIDTH, 40]
    assert resized([26, 120, None, 90, 80, 40], 3, -500) == [26, 120, None, MIN_WIDTH, 80 + 90 - MIN_WIDTH, 40]


def test_fill_column_last_does_nothing():
    assert resized([26, 120, None], 2, 30) == [26, 120, None]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("test_columns: ok")
