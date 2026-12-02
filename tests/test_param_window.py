# -*- coding: utf-8 -*-
"""Param's list: the XAML column headings match the row widths built in code. Run: py -3 tests/test_param_window.py"""
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIB = os.path.join(ROOT, "lib", "param")


def test_headings_match_row_widths():
    xaml = io.open(os.path.join(LIB, "ParamWindow.xaml"), encoding="utf-8").read()
    head = xaml.split("Column headings")[1].split("</Grid.ColumnDefinitions>")[0]
    xaml_widths = re.findall(r'Width="([^"]+)"', head)
    code = io.open(os.path.join(LIB, "dialog.py"), encoding="utf-8").read()
    widths = re.search(r"_WIDTHS = \(([^)]*)\)", code).group(1)
    code_widths = ["*" if w.strip() == "None" else w.strip() for w in widths.split(",")]
    assert xaml_widths == code_widths, (xaml_widths, code_widths)
    assert 'x:Name="in_head"' in xaml


if __name__ == "__main__":
    try:
        test_headings_match_row_widths()
        print("PASS test_headings_match_row_widths")
    except Exception as ex:
        print("FAIL test_headings_match_row_widths: {!r}".format(ex))
        sys.exit(1)
