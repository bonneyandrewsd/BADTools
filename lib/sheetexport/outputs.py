# -*- coding: utf-8 -*-
"""Write one file each: PDF, DWG, image, and schedule tables (Excel or CSV). None of these change the model."""
import io
import os

from Autodesk.Revit import DB
from System.Collections.Generic import List

from sheetexport import PDF_CHOICES, REVIT_DEFAULT_DWG, advanced, tables
from transmittal import xlsx


def _ids(ids):
    return List[DB.ElementId](list(ids))


def _enum(enum_name, value):
    """DB.<enum_name>.<value>, or None if this Revit version doesn't have it (then Revit's own default stays)."""
    return getattr(getattr(DB, enum_name, None), value, None)


def _set(opts, prop, value):
    if value is not None and hasattr(opts, prop):
        setattr(opts, prop, value)


def pdf(doc, folder, name, ids, choice, adv=None):
    """One PDF holding every view in `ids`, in that order. Exported as one "combined" file so it gets our name."""
    adv = advanced.clean(adv)
    opts = DB.PDFExportOptions()
    opts.Combine = True
    opts.FileName = name
    opts.ColorDepth = {1: DB.ColorDepthType.BlackLine, 2: DB.ColorDepthType.GrayScale}.get(
        PDF_CHOICES.index(choice), DB.ColorDepthType.Color)
    opts.AlwaysUseRaster = choice == PDF_CHOICES[3]
    _set(opts, "PaperFormat", _enum("ExportPaperFormat", adv["paper"]))   # Default = each sheet's own size
    _set(opts, "PaperOrientation", _enum("PageOrientationType", adv["orientation"]))
    _set(opts, "PaperPlacement", _enum("PaperPlacementType", adv["placement"]))
    _set(opts, "ZoomType", _enum("ZoomType", adv["zoom"]))
    _set(opts, "ZoomPercentage", adv["zoom_percent"])
    _set(opts, "ExportQuality", _enum("PDFExportQualityType", adv["vector_dpi"]))
    _set(opts, "RasterQuality", _enum("RasterQualityType", adv["raster"]))
    opts.HideCropBoundaries = adv["hide_crop"]
    opts.HideScopeBoxes = adv["hide_scope"]
    opts.HideReferencePlane = adv["hide_planes"]
    opts.HideUnreferencedViewTags = adv["hide_tags"]
    _set(opts, "ReplaceHalftoneWithThinLines", adv["thin_halftone"])
    if not doc.Export(folder, _ids(ids), opts):
        raise IOError("Revit didn't write the PDF.")
    return os.path.join(folder, name + ".pdf")


def dwg(doc, folder, name, view_id, setup, adv=None):
    adv = advanced.clean(adv)
    saved = DB.DWGExportOptions.GetPredefinedOptions(doc, setup) if setup and setup != REVIT_DEFAULT_DWG else None
    opts = saved or DB.DWGExportOptions()
    if saved is None:   # a saved setup is the office's agreed DWG format: keep its version and coordinates
        _set(opts, "FileVersion", _enum("ACADVersion", adv["dwg_version"]))
        opts.SharedCoords = adv["dwg_shared"]
    opts.MergedViews = not adv["dwg_xrefs"]  # default: one file per sheet, not one per viewport plus xrefs
    pcp = os.path.join(folder, name + ".pcp")
    had_pcp = os.path.exists(pcp)
    if not doc.Export(folder, name, _ids([view_id]), opts):
        raise IOError("Revit didn't write the DWG.")
    if not had_pcp and os.path.exists(pcp):
        os.remove(pcp)  # Revit's plot-style note beside every DWG; nobody receiving drawings needs it
    return os.path.join(folder, name + ".dwg")


def image(doc, folder, name, view_id, choice, adv=None):
    adv = advanced.clean(adv)
    png = choice.startswith("PNG")
    ext = ".png" if png else ".jpg"
    opts = DB.ImageExportOptions()
    opts.ExportRange = DB.ExportRange.SetOfViews
    opts.SetViewsAndSheets(_ids([view_id]))
    opts.FilePath = os.path.join(folder, name)
    kind = DB.ImageFileType.PNG if png else DB.ImageFileType.JPEGLossless
    opts.HLRandWFViewsFileType = kind
    opts.ShadowViewsFileType = kind
    dpi = choice.split()[-2]   # "PNG, 300 dpi" -> "300"
    opts.ImageResolution = _enum("ImageResolution", "DPI_" + dpi) or DB.ImageResolution.DPI_300
    if adv["image_fit"]:
        opts.ZoomType = DB.ZoomFitType.FitToPage
        opts.PixelSize = adv["image_pixels"]
        opts.FitDirection = _enum("FitDirectionType", adv["image_direction"])
    else:
        opts.ZoomType = DB.ZoomFitType.Zoom
        opts.Zoom = 100  # true size at the chosen dpi
    doc.ExportImage(opts)
    # Revit adds " - Sheet - A-1000 - Name" itself; rename to the name the person chose.
    written = os.path.join(folder, name + DB.ImageExportOptions.GetFileName(doc, view_id) + ext)
    target = os.path.join(folder, name + ext)
    if not os.path.exists(written):
        raise IOError("Revit didn't write the image.")
    if os.path.exists(target):
        os.remove(target)
    os.rename(written, target)
    return target


def schedule_table(schedule):
    """The schedule as Revit shows it, split into title, column headings and data (tables.Table)."""
    data = schedule.GetTableData()
    found = []
    for section_type in (DB.SectionType.Header, DB.SectionType.Body):
        section = data.GetSectionData(section_type)
        rows = []
        if section is not None:
            for r in range(section.FirstRowNumber, section.LastRowNumber + 1):
                rows.append([schedule.GetCellText(section_type, r, c)
                             for c in range(section.FirstColumnNumber, section.LastColumnNumber + 1)])
        found.append(rows)
    return tables.split(found[0], found[1], schedule.Definition.ShowHeaders)


def _sheet_rows(table):
    """Rows for xlsx: title (bold, larger), a gap, bold headings, then the data; and how many rows to freeze."""
    widths = tables.column_widths(table)
    rows = [(r, "title", 24) for r in table.title]
    if rows:
        rows.append(([], "text", 10))
    rows += [(r, "heading", tables.row_height(r, widths)) for r in table.headings]
    freeze = len(rows) if table.headings else 0
    rows += [(r, "text", tables.row_height(r, widths)) for r in table.data]
    return rows, widths, freeze


def write_xlsx(path, named_tables):
    """named_tables: [(schedule name, tables.Table)], one tab each."""
    return xlsx.save_tables(path, [(name,) + _sheet_rows(table) for name, table in named_tables])


def _csv_cell(text):
    text = u"{}".format(text)
    return u'"{}"'.format(text.replace(u'"', u'""')) if any(c in text for c in u',"\n\r') else text


def write_csv(path, rows):
    # UTF-8 with a BOM so Excel shows ², ° and accents when the file is double-clicked. Written as bytes in one
    # go: IronPython's "utf-8-sig" text writer repeats the BOM on every write.
    text = u"﻿" + u"".join(u",".join(_csv_cell(c) for c in row) + u"\r\n" for row in rows)
    with io.open(path, "wb") as f:
        f.write(text.encode("utf-8"))
    return path
