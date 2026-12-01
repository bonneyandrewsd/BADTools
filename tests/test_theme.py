# -*- coding: utf-8 -*-
"""Theme checks. Run from the extension folder: py -3 tests/test_theme.py"""
import glob
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lib"))

from bonneytools import theme  # noqa: E402

PARAM_ICONS = os.path.join(ROOT, "BAD Tools.tab", "Parameters.panel", "SharedParameters.pushbutton")


def test_palettes_match():
    assert set(theme.PALETTES["light"]) == set(theme.PALETTES["dark"])
    assert "Danger" in theme.PALETTES["light"]


def test_values():
    assert theme.PALETTES["light"]["Success"] == "#2A7430"
    assert theme.PALETTES["light"]["Danger"] == "#B3261E"
    assert theme.PALETTES["dark"]["Danger"] == "#FF8A80"


def test_load_fills_markers():
    for dark in (False, True):
        xaml = theme.load(os.path.join(ROOT, "lib", "param", "ParamWindow.xaml"), PARAM_ICONS, dark)
        assert "<!--THEME-->" not in xaml and "__ICON__" not in xaml
        assert 'x:Key="DangerButton"' in xaml
        icon = re.search(r'Source="([^"]+)"', xaml).group(1).replace("&amp;", "&")
        assert os.path.isfile(icon), icon
        assert icon.endswith("icon.dark.png") == dark


def _keys_defined(text):
    return set(re.findall(r'x:Key="([^"]+)"', text))


def test_keys_used_exist():
    shared = set(theme.PALETTES["light"]) | _keys_defined(
        io.open(os.path.join(ROOT, "lib", "bonneytools", "Theme.xaml"), encoding="utf-8").read())
    missing = []
    for path in glob.glob(os.path.join(ROOT, "lib", "*", "*.xaml")):
        text = io.open(path, encoding="utf-8").read()
        known = shared | _keys_defined(text)
        for key in re.findall(r'\{(?:Static|Dynamic)Resource ([\w.]+)\}', text):
            if key not in known:
                missing.append("{}: {}".format(os.path.basename(path), key))
    assert not missing, missing


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print("PASS " + name)
            except Exception as ex:  # report every failure, not just the first
                failed += 1
                print("FAIL {}: {!r}".format(name, ex))
    sys.exit(1 if failed else 0)
