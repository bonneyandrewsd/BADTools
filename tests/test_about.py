# -*- coding: utf-8 -*-
"""About window logic that runs without Revit. Run: py -3 tests/test_about.py"""
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from bonneytools import about  # noqa: E402


def test_dev_copy_is_anything_but_the_installed_folder():
    assert about.is_dev_copy("C:/x/BADTools.extension", "C:/A") is True


def test_installed_copy_is_not_dev():
    assert about.is_dev_copy("C:/A/pyRevit/Extensions/BADTools.extension", "C:/A") is False


def test_installed_copy_ignores_case_and_trailing_slash():
    assert about.is_dev_copy(r"c:\a\PYREVIT\Extensions\badtools.extension" + "\\", "C:/A") is False


def test_find_pyrevit_falls_back_to_master_clone():
    appdata = tempfile.mkdtemp()
    old_path = os.environ.get("PATH", "")
    try:
        exe = os.path.join(appdata, "pyRevit-Master", "bin", "pyrevit.exe")
        os.makedirs(os.path.dirname(exe))
        open(exe, "w").close()
        os.environ["PATH"] = ""
        assert about.find_pyrevit(appdata) == exe
    finally:
        os.environ["PATH"] = old_path
        shutil.rmtree(appdata)


def test_find_pyrevit_none_when_missing():
    appdata = tempfile.mkdtemp()
    old_path = os.environ.get("PATH", "")
    try:
        os.environ["PATH"] = ""
        assert about.find_pyrevit(appdata) is None
    finally:
        os.environ["PATH"] = old_path
        shutil.rmtree(appdata)


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS " + name)
            except Exception as ex:
                failed += 1
                print("FAIL {}: {!r}".format(name, ex))
    sys.exit(1 if failed else 0)
