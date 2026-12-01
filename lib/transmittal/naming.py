# -*- coding: utf-8 -*-
"""ISO 19650-style file names: the project's name from Project Information plus the issued revision.

    <Project File Name>-<Revision>                        e.g. 24017-ABC-XX-ZZ-M3-A-0001-P03
    <ProjectNumber>-<Originator>[-<ProjectName>]-<Revision>  if Project File Name is empty

The field order and sources come from config/naming.json (office default),
optionally overridden by %APPDATA%\\Handover\\naming.json (per person).
"""
import datetime
import json
import os
import re

from System import String
from System.Globalization import CharUnicodeInfo, UnicodeCategory
from System.Text import NormalizationForm

_EXT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OFFICE_CONFIG = os.path.join(_EXT_ROOT, "config", "naming.json")
USER_CONFIG = os.path.join(os.environ.get("APPDATA", ""), "Handover", "naming.json")

# Values Revit's default templates put in Project Information. Treat as empty.
_PLACEHOLDERS = set([
    "project number", "project name", "owner", "project status",
    "issue date", "enter address here", "client name",
])

_BAD_FILE_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_NOT_ALNUM = re.compile(r"[^A-Za-z0-9]")

# Long project names would push the output path toward Windows' 260-character limit,
# because the name is used twice (folder and file).
MAX_FIELD_LENGTH = 40
MAX_NAME_LENGTH = 80  # the whole Project File Name, for the same reason


def load_config():
    path = USER_CONFIG if os.path.isfile(USER_CONFIG) else OFFICE_CONFIG
    with open(path) as f:
        return json.load(f)


def _read_source(doc, source):
    kind, _, arg = source.partition(":")
    info = doc.ProjectInformation
    if kind == "builtin":
        value = getattr(info, arg, None)
    elif kind == "param":
        param = info.LookupParameter(arg)
        value = (param.AsString() or param.AsValueString()) if param else None
    else:
        value = None
    value = (value or "").strip()
    return "" if value.lower() in _PLACEHOLDERS else value


def sanitize_field(value):
    """Turn one raw parameter value into a safe ISO 19650 name field.

    The hyphen is the separator between fields, so it must not appear inside
    a field. Examples of raw values you'll meet:
        "24017"              -> project number, already clean
        "BDA Ltd."           -> originator with a space and a full stop
        "Riverside Housing - Phase 2"
        "Ångström Café"      -> non-ASCII letters
    Return "" if nothing usable is left (build_name then treats it as missing).

    Rule: strip accents (Café -> Cafe), keep only A-Z a-z 0-9, keep the case
    people typed, and cap the length so the full output path stays short.
        "BDA Ltd."                    -> "BDALtd"
        "Riverside Housing - Phase 2" -> "RiversideHousingPhase2"
        "Ångström Café"               -> "AngstromCafe"
    """
    if not value:
        return ""
    return _NOT_ALNUM.sub(u"", _strip_accents(value))[:MAX_FIELD_LENGTH]


def _strip_accents(value):
    """Café -> Cafe. .NET normalisation splits "é" into "e" + an accent mark, then the marks are dropped.
    (IronPython strings are .NET strings, so this works the same on every Revit version.)"""
    decomposed = String(value).Normalize(NormalizationForm.FormD)
    return u"".join(
        c for c in decomposed
        if CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark
    )


def sanitize_name(value):
    """Clean the whole project name typed in Project File Name, e.g. "24017-ABC-XX-ZZ-M3-A-0001".

    Unlike sanitize_field, hyphens stay: they separate the ISO 19650 fields inside it.
    Return "" if nothing usable is left (build then falls back to the separate fields).
    """
    if not value:
        return ""
    plain = _strip_accents(value)
    # Spaces and other characters go (like sanitize_field); hyphens stay, but never doubled or at the ends.
    kept = re.sub(r"[^A-Za-z0-9-]", u"", plain)
    return re.sub(r"-{2,}", u"-", kept).strip(u"-")[:MAX_NAME_LENGTH].rstrip(u"-")


PARAM_KEY = "_file_name_param"  # key in read_inputs() for the value of config["file_name_param"]


def read_inputs(doc, config=None):
    """Read the Project Information values the name is built from, once.

    A closed model is opened only briefly, so the values are kept and the name is
    built later (and again each time the user picks another splash sheet).
    """
    config = config or load_config()
    inputs = {}
    if config.get("file_name_param"):
        inputs[PARAM_KEY] = _read_source(doc, "param:" + config["file_name_param"])
    for field in config["fields"]:
        if field["source"] != "date":
            inputs[field["key"]] = _read_source(doc, field["source"])
    return inputs


def build(inputs, revision, config=None, now=None):
    """The file name (no extension): <Project File Name>-<revision>, e.g. 24017-ABC-XX-ZZ-M3-A-0001-P03.

    If the Project File Name is empty, the config's fields are used instead of it.
    Returns (name, missing_keys, filled_keys, from_param):
      filled_keys:  required parts that were empty and got the config's "missing_value" (e.g. XX)
      missing_keys: required parts that were empty with no missing_value set
      from_param:   True if the Project File Name was used
    """
    config = config or load_config()
    now = now or datetime.datetime.now()
    placeholder = sanitize_field(config.get("missing_value", ""))
    parts, missing, filled = [], [], []

    def add(key, value, required):
        if value:
            parts.append(value)
        elif required and placeholder:
            parts.append(placeholder)
            filled.append(key)
        elif required:
            missing.append(key)

    base = sanitize_name(inputs.get(PARAM_KEY, ""))
    if base:
        parts.append(base)
    else:
        for field in config["fields"]:
            if field["source"] == "date":
                raw = now.strftime(config.get("date_format", "%Y%m%d"))
            else:
                raw = inputs.get(field["key"], "")
            add(field["key"], sanitize_field(raw), field.get("required"))
    add("Revision", sanitize_field(revision or ""), True)
    return config["separator"].join(parts), missing, filled, bool(base)


def safe_file_name(text):
    """Clean a name the user typed: remove characters Windows doesn't allow in file names."""
    return _BAD_FILE_CHARS.sub("", text or "").strip().rstrip(".")
