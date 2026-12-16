# -*- coding: utf-8 -*-
"""Resizable columns for lists whose rows are separate Grids (built in code, no data binding).

Drag the line at a heading's right edge: that column, in the heading and every row, follows. The fill column
(width None) has no width of its own, so its line resizes the column after it instead.
"""
from System.Windows import GridLength, GridUnitType
from System.Windows.Controls import ColumnDefinition, Grid
from System.Windows.Controls.Primitives import Thumb

MIN_WIDTH = 30


def resized(widths, index, delta):
    """New widths after dragging column `index`'s right edge by `delta` pixels, so the line follows the mouse.

    Left of the fill column, the column widens and the fill takes up the difference. From the fill column on, the
    columns are pinned to the list's right edge, so the width moves between this column and the next one
    (widening a column alone there would push its left edge, not the line being dragged). Plain Python, tested.
    """
    out = list(widths)
    fill = out.index(None) if None in out else len(out)
    if index < fill:
        out[index] = max(MIN_WIDTH, out[index] + delta)
    elif index + 1 < len(out):
        if out[index] is not None:   # keep both columns at least MIN_WIDTH
            delta = max(MIN_WIDTH - out[index], delta)
            out[index] += min(delta, out[index + 1] - MIN_WIDTH)
        out[index + 1] = max(MIN_WIDTH, out[index + 1] - delta)
    return out


class Columns(object):
    def __init__(self, widths, on_change=None):
        self.widths = list(widths)
        self.on_change = on_change   # called with the widths after a drag, e.g. to remember them
        self._grids = []

    def add(self, grid):
        """Give a row (or the heading) its column definitions."""
        for w in self.widths:
            col = ColumnDefinition()
            col.Width = GridLength(1, GridUnitType.Star) if w is None else GridLength(w)
            grid.ColumnDefinitions.Add(col)
        self._grids.append(grid)
        return grid

    def forget_rows(self):
        """The list was cleared: stop updating its old rows (headings stay)."""
        self._grids = [g for g in self._grids if getattr(g, "Tag", None) == "heading"]

    def grips(self, heading, style, skip=(0,)):
        """Add a drag line to each heading column except `skip` and the last."""
        heading.Tag = "heading"
        if heading not in self._grids:
            self._grids.append(heading)
        for i in range(len(self.widths) - 1):
            if i in skip or (self.widths[i] is None and self.widths[i + 1] is None):
                continue
            grip = Thumb()
            grip.Style = style
            grip.DragDelta += lambda s, a, i=i: self._drag(i, a.HorizontalChange)
            Grid.SetColumn(grip, i)
            heading.Children.Add(grip)

    def _drag(self, index, delta):
        new = resized(self.widths, index, delta)
        for i, (old, w) in enumerate(zip(self.widths, new)):
            if old != w:
                for grid in self._grids:
                    grid.ColumnDefinitions[i].Width = GridLength(w)
        self.widths = new
        if self.on_change:
            self.on_change(new)
