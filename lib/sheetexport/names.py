# -*- coding: utf-8 -*-
"""File names from patterns like "{Project Number}-ABC-XX-ZZ-DR-{Sheet Number}-{Current Revision}". No Revit here."""
import datetime
import re
from collections import OrderedDict

_PIECE = re.compile(r"\{([^{}]+)\}")
_BAD_FILE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_REPEATS = re.compile(r"([-_ ])\1+")   # "--" left by an empty piece, or "  " left by a removed character
_ENDS = u"-_. "
SHEET_NUMBER = u"Sheet Number"
DATE = u"Date"

# ISO 216 A sizes in mm (long side, short side)
_A_SIZES = (("A0", 1189, 841), ("A1", 841, 594), ("A2", 594, 420), ("A3", 420, 297), ("A4", 297, 210))


def pieces(pattern):
    """The parameter names a pattern uses, in order."""
    return [p.strip() for p in _PIECE.findall(pattern or u"")]


def render(pattern, values, today=None):
    """Fill the {pieces} from `values` (parameter name -> text) and make the result a safe Windows file name."""
    def fill(match):
        key = match.group(1).strip()
        if key == DATE:
            return (today or datetime.date.today()).strftime("%Y%m%d")
        return u"{}".format(values.get(key) or u"")
    text = _BAD_FILE_CHARS.sub(u"", _PIECE.sub(fill, pattern or u""))
    return _REPEATS.sub(r"\1", text).strip(_ENDS)


def group_name(pattern, values, group):
    """A combined PDF's name: the sheet pattern with the group in place of the sheet number."""
    if SHEET_NUMBER in pieces(pattern):
        named = dict(values)
        named[SHEET_NUMBER] = group
        return render(pattern, named)
    return render(u"{}-{}".format(render(pattern, values), _BAD_FILE_CHARS.sub(u"", group)), {})


def unique(names):
    """Same order; a repeat (capitals ignored, as Windows does) gets " (2)", " (3)"..."""
    seen, out = {}, []
    for name in names:
        n = seen.get(name.lower(), 0) + 1
        seen[name.lower()] = n
        out.append(name if n == 1 else u"{} ({})".format(name, n))
    return out


def groups(items, keys_of, other=u"Other"):
    """Group items in first-seen order. keys_of(item) gives a list: an item can be in several groups, or none (other)."""
    out = OrderedDict()
    for item in items:
        for key in (keys_of(item) or [other]):
            out.setdefault(key, []).append(item)
    if other in out:
        out[other] = out.pop(other)  # "Other" last
    return out


def paper_size(width_mm, height_mm):
    """"A1" for an ISO sheet (either way round, within 3 mm), else "500x300"; "" if unknown."""
    long_side, short_side = max(width_mm, height_mm), min(width_mm, height_mm)
    if not long_side:
        return u""
    for name, a, b in _A_SIZES:
        if abs(long_side - a) <= 3 and abs(short_side - b) <= 3:
            return name
    return u"{}x{}".format(int(round(long_side)), int(round(short_side)))


def join_pieces(before, chosen, after, sep=u"-"):
    """The text to insert for the parameters `chosen`, between `before` and `after` in the name box:
    {A}-{B}, with a separator added next to existing text unless one is already there."""
    text = sep.join(u"{" + name + u"}" for name in chosen)
    if before and before[-1] not in u"-_. ":
        text = sep + text
    if after and after[0] not in u"-_. ":
        text = text + sep
    return text
