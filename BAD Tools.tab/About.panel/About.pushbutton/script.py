# -*- coding: utf-8 -*-
"""About BAD Tools: version, what each tool does, Check for updates."""
import os

from bonneytools import about, problem

try:
    about.show()
except Exception:
    problem.unexpected("About", os.path.dirname(__file__))
