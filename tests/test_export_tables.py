# -*- coding: utf-8 -*-
"""Export: schedule rows into title / headings / data, and Excel column sizes. Run: py -3 tests/test_export_tables.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from sheetexport import tables  # noqa: E402


def test_split_finds_headings_before_the_blank_row():
    t = tables.split([["Door Schedule", ""]], [["Mark", "Width"], ["", ""], ["D01", "926"], ["", ""], ["D02", "926"]], True)
    assert t.title == [["Door Schedule", ""]]
    assert t.headings == [["Mark", "Width"]]
    assert t.data == [["D01", "926"], ["D02", "926"]]


def test_split_grouped_headings_are_two_rows():
    t = tables.split([], [["Size", ""], ["Width", "Height"], ["", ""], ["926", "2040"]], True)
    assert t.headings == [["Size", ""], ["Width", "Height"]]
    assert t.data == [["926", "2040"]]


def test_split_without_blank_row_takes_one_heading_row():
    t = tables.split([], [["Mark"], ["D01"], ["D02"]], True)
    assert t.headings == [["Mark"]] and t.data == [["D01"], ["D02"]]


def test_split_headings_hidden():
    t = tables.split([], [["D01"], ["D02"]], False)
    assert t.headings == [] and t.data == [["D01"], ["D02"]]


def test_widths_fit_data_and_headings_only_need_their_longest_word():
    t = tables.Table([], [["Fire Rating Description", "Mark"]], [["FD30", "D1"], ["FD60S", "D2"]])
    assert tables.column_widths(t) == [13, 8]   # "Description" + 2; Mark is short, so the minimum


def test_widths_are_capped_so_long_text_wraps():
    t = tables.Table([], [["Comments"]], [["x" * 200]])
    assert tables.column_widths(t) == [tables.MAX_WIDTH]


def test_row_height_grows_with_wrapped_lines():
    one = tables.row_height(["short"], [20])
    three = tables.row_height(["y" * 50], [20])   # 50 characters in 19 per line = 3 lines
    assert one == tables.LINE_HEIGHT + tables.PADDING
    assert three == 3 * tables.LINE_HEIGHT + tables.PADDING


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("test_export_tables: ok")
