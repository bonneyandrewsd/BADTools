# -*- coding: utf-8 -*-
"""Param: see which shared parameters are in the project, and load several at once
onto the categories you pick.

Runs under pyRevit's IronPython (2.7 on older pyRevit, 3.4 on pyRevit 6), so keep the
syntax compatible with both: no f-strings, no type hints, use .format().
"""

# The version number lives in bonneytools.__version__ (one for the whole extension).


class ParamError(Exception):
    """An expected problem, with a message the user can act on."""


class Cancelled(Exception):
    """The user pressed Cancel on the progress bar."""


def norm_guid(text):
    """GUIDs as lower-case text without braces, so they compare reliably."""
    return (text or "").strip().strip("{}").lower()
