# -*- coding: utf-8 -*-
"""Param's list: the XAML column headings match the row widths built in code. Run: py -3 tests/test_param_window.py"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "lib", "param")


def test_headings_match_row_widths():
    """Headings and rows line up because both get their columns from the same Columns(_WIDTHS)."""
    xaml = io.open(os.path.join(LIB, "ParamWindow.xaml"), encoding="utf-8").read()
    head = xaml.split('x:Name="head_grid"')[1].split("</Grid>")[0]
    assert "ColumnDefinition" not in head, "the heading must not set its own widths"
    code = io.open(os.path.join(LIB, "dialog.py"), encoding="utf-8").read()
    assert "self.cols = Columns(_WIDTHS)" in code and "self.cols.add(self.head_grid)" in code
    assert "self.cols.add(Grid())" in code   # every row
    assert 'x:Name="in_head"' in xaml

if __name__ == "__main__":
    try:
        test_headings_match_row_widths()
        print("PASS test_headings_match_row_widths")
    except Exception as ex:
        print("FAIL test_headings_match_row_widths: {!r}".format(ex))
        sys.exit(1)
