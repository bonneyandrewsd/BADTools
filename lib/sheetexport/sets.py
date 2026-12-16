# -*- coding: utf-8 -*-
"""Saved export sets as text: {set name: settings}. storage.py keeps the text in the model."""
import json


def dumps(all_sets):
    return json.dumps(all_sets, sort_keys=True)


def loads(text):
    """Never fails: text from an older or damaged save gives no sets rather than an error."""
    try:
        data = json.loads(text or u"{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}
