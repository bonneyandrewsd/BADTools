# -*- coding: utf-8 -*-
"""Export: which files a job makes (names and PDF groups), without Revit. Run: py -3 tests/test_export_run.py"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from sheetexport import run  # noqa: E402

PROJECT = {"Project Number": "24017"}


class Fake(object):
    """Stands in for collect.Item."""
    def __init__(self, kind, number, name, sets=(), rev="P03", series=""):
        self.kind, self.uid = kind, kind + number + name
        self.cells = [number, name] if kind == "sheet" else (["Floor Plan", name] if kind == "view" else [name])
        self.sets = list(sets)
        self._v = dict(PROJECT, **{"Sheet Number": number, "Sheet Name": name, "Current Revision": rev,
                                    "View Name": name, "Drawing Series": series})

    def values(self, project):
        return self._v


def _job(**kw):
    job = run.Job()
    job.sheet_pattern = "{Project Number}-{Sheet Number}-{Current Revision}"
    job.view_pattern = "{Project Number}-{View Name}"
    job.sheets = [Fake("sheet", "A-1000", "Ground", ["GA Plans"], series="100"),
                  Fake("sheet", "A-1001", "First", ["GA Plans", "Tender"], series="100"),
                  Fake("sheet", "A-2000", "Doors", [], series="200")]
    job.views = [Fake("view", "", "Level 00 / Coord")]
    for k, v in kw.items():
        setattr(job, k, v)
    return job


def test_each_sheet_and_view_gets_its_own_pdf():
    got = run.pdf_files(_job(), PROJECT)
    assert [name for name, _ in got] == ["24017-A-1000-P03", "24017-A-1001-P03", "24017-A-2000-P03",
                                         "24017-Level 00 Coord"]


def test_one_pdf_uses_set_name():
    got = run.pdf_files(_job(combine=run.ONE, set_name="Tender issue"), PROJECT)
    assert [(n, len(items)) for n, items in got] == [("24017-Tender issue-P03", 4)]


def test_groups_by_sheet_set_views_and_other_last():
    got = run.pdf_files(_job(combine=run.GROUP), PROJECT)
    assert [(n, [i.cells[1] for i in items]) for n, items in got] == [
        ("24017-GA Plans-P03", ["Ground", "First"]), ("24017-Tender-P03", ["First"]),
        ("24017-Views-P03", ["Level 00 / Coord"]), ("24017-Other-P03", ["Doors"])]


def test_groups_by_a_sheet_parameter():
    got = run.pdf_files(_job(combine=run.GROUP, group_by="Drawing Series", views=[]), PROJECT)
    assert [n for n, _ in got] == ["24017-100-P03", "24017-200-P03"]


def test_same_names_are_made_unique():
    job = _job(sheet_pattern="{Project Number}")
    assert sorted(run.file_names(job, PROJECT).values())[:3] == ["24017", "24017 (2)", "24017 (3)"]


def _read(name):
    with open(os.path.join(ROOT, "lib", "sheetexport", name), encoding="utf-8") as f:
        return f.read()


def test_schedule_choices_saved_before_the_rename_still_work():
    from sheetexport import OLD_CHOICES, SCHEDULE_CHOICES
    assert OLD_CHOICES["Excel, one workbook"] == SCHEDULE_CHOICES[0]
    assert OLD_CHOICES["Excel, one file each"] == SCHEDULE_CHOICES[1]
    assert OLD_CHOICES["CSV, one file each"] == SCHEDULE_CHOICES[2]


def test_every_xaml_handler_exists():
    dialog = _read("dialog.py")
    defined = set(re.findall(r"^    def (\w+)\(self, (?:sender, args|\*args)\)", dialog, re.M))
    for xaml in ("ExportWindow.xaml", "DoneWindow.xaml", "AdvancedWindow.xaml"):
        handlers = set(re.findall(r'\s(?:Click|Checked|Unchecked|SelectionChanged|TextChanged)="(\w+)"', _read(xaml)))
        missing = sorted(handlers - defined)
        assert not missing, xaml + " handlers missing in dialog.py: " + ", ".join(missing)


def test_no_numbers_assigned_to_enum_properties():
    bad = re.findall(r"\.(VerticalAlignment|HorizontalAlignment|TextTrimming|Visibility|FontWeight)\s*=\s*\d",
                     _read("dialog.py"))
    assert not bad, "numbers assigned to enum properties: " + ", ".join(bad)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
    print("test_export_run: ok")
