# -*- coding: utf-8 -*-
"""Handover: clean, ISO-named Revit transmittals with workset selection.

Everything in this package runs under pyRevit's IronPython 2.7 engine, so keep
the syntax 2.7-compatible (no f-strings, no type hints).
"""

# The version number lives in bonneytools.__version__ (one for the whole extension).


class TransmittalError(Exception):
    """An expected problem, with a message the user can act on."""


class Cancelled(Exception):
    """The user pressed Cancel on the progress bar."""
