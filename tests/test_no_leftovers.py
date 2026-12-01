# -*- coding: utf-8 -*-
"""Nothing still refers to the old per-tool theme, compat or version. Run: py -3 tests/test_no_leftovers.py"""
import glob
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = [p for p in glob.glob(os.path.join(ROOT, "**", "*.py"), recursive=True) if os.sep + "tests" + os.sep not in p]

# from transmittal/param import ... compat | theme | __version__
OLD_IMPORT = re.compile(r"from (transmittal|param) import [^\n]*\b(compat|theme|__version__)\b"
                        r"|from (transmittal|param)\.(compat|theme) import")


def _hits(pattern):
    out = []
    for path in FILES:
        text = io.open(path, encoding="utf-8").read()
        if pattern.search(text):
            out.append(os.path.relpath(path, ROOT))
    return out


def test_no_old_imports():
    assert not _hits(OLD_IMPORT), _hits(OLD_IMPORT)


def test_no_old_version_labels():
    pattern = re.compile(r'"Handover \{\}"|Handover version|"Param \{\}"')
    assert not _hits(pattern), _hits(pattern)


def test_every_theme_load_passes_icons():
    pattern = re.compile(r"theme\.load\(\s*[A-Z_]+\s*\)")  # one argument = the old signature
    assert not _hits(pattern), _hits(pattern)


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
