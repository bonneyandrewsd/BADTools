# -*- coding: utf-8 -*-
"""Export: sheets, views and schedules to PDF, DWG, images and Excel/CSV, named from parameters.

Pure Python (tested without Revit): names, sets. Revit: collect, outputs, storage, run. Window: dialog.
"""


# The choices in the window's drop-downs (also what export sets store).
PDF_CHOICES = ["Colour, vector", "Black and white, vector", "Grey, vector", "Colour, raster"]
IMAGE_CHOICES = ["PNG, 300 dpi", "PNG, 150 dpi", "PNG, 600 dpi", "PNG, 72 dpi",
                 "JPG, 300 dpi", "JPG, 150 dpi", "JPG, 600 dpi", "JPG, 72 dpi"]
SCHEDULE_CHOICES = ["Excel, all in one file", "Excel, a file for each", "CSV, a file for each"]
# Labels used before 16 Dec 2026, still found in saved export sets -> today's label.
OLD_CHOICES = dict(zip(["Excel, one workbook", "Excel, one file each", "CSV, one file each"], SCHEDULE_CHOICES))
REVIT_DEFAULT_DWG = "Revit's defaults"


class Cancelled(Exception):
    """The person pressed Cancel on the progress bar."""
