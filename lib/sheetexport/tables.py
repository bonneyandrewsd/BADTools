# -*- coding: utf-8 -*-
"""Schedule tables: split Revit's rows into title, headings and data, and size the Excel columns. No Revit here."""
import math

MIN_WIDTH, MAX_WIDTH = 8, 40     # Excel column widths, in characters; longer text wraps
LINE_HEIGHT, PADDING = 15.0, 6.0  # points per wrapped line, plus breathing room per row


def _empty(row):
    return not any(u"{}".format(c).strip() for c in row)


class Table(object):
    """title: rows above the schedule (its name); headings: column heading rows; data: the rest. All lists of text."""

    def __init__(self, title, headings, data):
        self.title, self.headings, self.data = title, headings, data

    def rows(self):
        """Everything in order, for CSV."""
        return self.title + self.headings + self.data


def split(header_rows, body_rows, show_headers):
    """Revit's body starts with the column headings (one row, or more when headings are grouped), then a blank
    row, then the data. Empty rows are dropped everywhere."""
    headings = []
    if show_headers and body_rows:
        cut = next((i for i, row in enumerate(body_rows[:4]) if _empty(row)), None)
        headings = body_rows[:cut] if cut else body_rows[:1]
        body_rows = body_rows[len(headings):]
    keep = lambda rows: [r for r in rows if not _empty(r)]
    return Table(keep(header_rows), keep(headings), keep(body_rows))


def column_widths(table):
    """Fit each column to its data; a heading only needs room for its longest word (it wraps)."""
    widths = []
    columns = max([len(r) for r in table.headings + table.data] or [0])
    for c in range(columns):
        data = [len(u"{}".format(r[c])) for r in table.data if c < len(r)]
        words = [len(w) for r in table.headings if c < len(r) for w in u"{}".format(r[c]).split()]
        widths.append(min(MAX_WIDTH, max([MIN_WIDTH] + [n + 2 for n in data + words])))
    return widths


def lines(text, width):
    """How many lines a wrapped cell needs at this column width."""
    usable = max(1, width - 1)
    return sum(max(1, int(math.ceil(len(part) / float(usable)))) for part in u"{}".format(text).split(u"\n"))


def row_height(row, widths):
    n = max([lines(text, widths[c]) for c, text in enumerate(row) if c < len(widths)] or [1])
    return n * LINE_HEIGHT + PADDING
