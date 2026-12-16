# -*- coding: utf-8 -*-
"""Export: file names from {Parameter} patterns, groups, paper sizes, saved sets. Run: py -3 tests/test_export_names.py"""
import datetime
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from sheetexport import names, sets  # noqa: E402

SHEET = {"Project Number": "24017", "Sheet Number": "A-1000", "Sheet Name": "GA Plan", "Current Revision": "P03"}
ISO = "{Project Number}-ABC-XX-ZZ-DR-{Sheet Number}-{Current Revision}"


def test_render_fills_pieces():
    assert names.render(ISO, SHEET) == "24017-ABC-XX-ZZ-DR-A-1000-P03"


def test_render_empty_piece_leaves_no_double_or_trailing_separator():
    values = dict(SHEET, **{"Current Revision": ""})
    assert names.render(ISO, values) == "24017-ABC-XX-ZZ-DR-A-1000"
    assert names.render("{Project Number}--{Sheet Number}", SHEET) == "24017-A-1000"


def test_render_removes_characters_windows_refuses():
    assert names.render("{View Name}", {"View Name": 'Level 00 / Coord: "B"'}) == "Level 00  Coord B".replace("  ", " ")


def test_render_keeps_spaced_dash_in_names():
    assert names.render("{View Name}", {"View Name": "Level 00 - Coordination"}) == "Level 00 - Coordination"


def test_render_date_and_unknown_piece():
    assert names.render("{Date}-{Nope}x", {}, today=datetime.date(2026, 12, 15)) == "20261215-x"


def test_pieces_lists_parameter_names():
    assert names.pieces(ISO) == ["Project Number", "Sheet Number", "Current Revision"]


def test_group_name_replaces_sheet_number_or_appends():
    assert names.group_name(ISO, SHEET, "GA Plans") == "24017-ABC-XX-ZZ-DR-GA Plans-P03"
    assert names.group_name("{Project Number}", SHEET, "Views") == "24017-Views"


def test_unique_adds_counter_ignoring_capitals():
    assert names.unique(["a", "A", "b", "a"]) == ["a", "A (2)", "b", "a (3)"]


def test_groups_keep_order_and_allow_several():
    got = names.groups(["s1", "s2", "s3"], {"s1": ["Plans"], "s2": ["Plans", "Tender"], "s3": []}.get, other="Other")
    assert list(got.items()) == [("Plans", ["s1", "s2"]), ("Tender", ["s2"]), ("Other", ["s3"])]


def test_paper_size():
    assert names.paper_size(420, 297) == "A3"
    assert names.paper_size(841, 594) == "A1"
    assert names.paper_size(1189.5, 841) == "A0"
    assert names.paper_size(500, 300) == "500x300"
    assert names.paper_size(0, 0) == ""


def test_sets_round_trip_and_bad_text():
    text = sets.dumps({"Tender": {"sheets": ["u1"], "pdf": True}})
    assert sets.loads(text) == {"Tender": {"sheets": ["u1"], "pdf": True}}
    assert sets.loads("") == {}
    assert sets.loads("not json") == {}
    assert sets.loads("[1, 2]") == {}



def test_join_pieces_into_an_empty_box():
    assert names.join_pieces(u"", [u"Project Number", u"Sheet Number"], u"") == u"{Project Number}-{Sheet Number}"


def test_join_pieces_adds_a_dash_next_to_existing_text():
    assert names.join_pieces(u"{Project Number}", [u"Sheet Number"], u"") == u"-{Sheet Number}"
    assert names.join_pieces(u"", [u"Sheet Number"], u"{Revision}") == u"{Sheet Number}-"


def test_join_pieces_keeps_the_separator_already_typed():
    assert names.join_pieces(u"ABC_", [u"Sheet Number"], u"") == u"{Sheet Number}"

if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("test_export_names: ok")
