# -*- coding: utf-8 -*-
"""The "Details for support" text in the problem window. Run: py -3 tests/test_problem.py"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from bonneytools import problem  # noqa: E402

FACTS = [("BAD Tools", "1.1.0"), ("Revit", "2024 (build 20260518_1515)"), ("Model", "Block C (workshared, local copy)")]
TRACE = ('Traceback (most recent call last):\n'
         '  File "C:\\Users\\x\\BADTools.extension\\lib\\transmittal\\revit_io.py", line 45, in open_model\n'
         'Exception: Cannot open the local model and the central model in the same Revit session\n')


def test_details_hold_tool_facts_message_and_trace():
    text = problem.details_text("Transmittal", u"Revit won't open this model.", FACTS, TRACE,
                                ext_root="C:\\Users\\x\\BADTools.extension")
    assert text.startswith("Tool: Transmittal"), text
    assert "Revit: 2024 (build 20260518_1515)" in text
    assert "Model: Block C (workshared, local copy)" in text
    assert u"What happened:\nRevit won't open this model." in text
    assert "Cannot open the local model" in text


def test_trace_paths_are_shortened_to_the_extension():
    text = problem.details_text("Transmittal", "x", FACTS, TRACE, ext_root="C:\\Users\\x\\BADTools.extension")
    assert "C:\\Users\\x" not in text
    assert 'File "lib\\transmittal\\revit_io.py", line 45' in text


def test_no_trace_means_no_technical_section():
    text = problem.details_text("Param", "Nothing was changed.", FACTS, None)
    assert "Technical detail" not in text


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
