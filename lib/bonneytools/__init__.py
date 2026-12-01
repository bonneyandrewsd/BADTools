# -*- coding: utf-8 -*-
"""BAD Tools: shared parts used by every tool (theme, compat, version, About).

Runs under pyRevit's IronPython (2.7 on Revit 2024 here, 3.4 elsewhere): no f-strings, no type hints, .format().
"""
import os

__version__ = "1.1.0"
REPO_URL = "https://github.com/bonneyandrewsd/BADTools"
EXT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
