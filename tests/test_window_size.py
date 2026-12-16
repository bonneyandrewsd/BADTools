# -*- coding: utf-8 -*-
"""Remembered window sizes: what's saved, and what comes back on a smaller screen. Run: py -3 tests/test_window_size.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from bonneytools import winsize  # noqa: E402


def test_saved_size_comes_back():
    assert winsize.fit("1300x900", (960, 480), (1920, 1040)) == (1300, 900)


def test_never_smaller_than_the_window_allows():
    assert winsize.fit("500x200", (960, 480), (1920, 1040)) == (960, 480)


def test_never_bigger_than_the_screen():
    # saved on a big monitor, opened on a laptop
    assert winsize.fit("2500x1400", (960, 480), (1366, 728)) == (1366, 728)


def test_nothing_or_rubbish_saved_opens_at_the_smallest_size_that_fits():
    for text in ("", None, "abc", "12x", "x9"):
        assert winsize.fit(text, (960, 480), (1920, 1040)) == (960, 480)


def test_a_screen_smaller_than_the_minimum_still_fits_the_screen():
    assert winsize.fit("", (970, 1100), (1366, 728)) == (970, 728)


def test_text_round_trip():
    assert winsize.text(1300.6, 899.4) == "1301x899"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("test_window_size: ok")
