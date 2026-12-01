# -*- coding: utf-8 -*-
"""A tiny Excel (.xlsx) writer for the transmittal log. It needs no Excel and no extra libraries.

An .xlsx file is a zip of a few XML files. This writes them directly with .NET's
ZipArchive, which works on Revit 2024 (.NET Framework 4.8) and 2025+ (.NET 8).

The sheet layout has two columns, label | value:
    title / subtitle   big heading across both columns
    section            dark band across both columns
    row                bold grey label + wrapped value, thin borders
    table_header       column headings for a small table (e.g. Category | Count)
"""
import math

import clr
clr.AddReference("System.IO.Compression")
from System.IO import FileMode, FileStream, StreamWriter  # noqa: E402
from System.IO.Compression import ZipArchive, ZipArchiveMode  # noqa: E402
from System.Text import UTF8Encoding  # noqa: E402

COL_WIDTHS = (32, 84)        # in Excel's "characters" units
LINE_HEIGHT = 15.0           # points per wrapped line at 11pt

# Style ids (positions in cellXfs below)
_DEFAULT, _TITLE, _SUBTITLE, _SECTION, _LABEL, _VALUE, _WARN, _HEAD = range(8)

_STYLES = u"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="6">
    <font><sz val="11"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><name val="Calibri"/></font>
    <font><b/><sz val="16"/><color rgb="FF1F3A5F"/><name val="Calibri"/></font>
    <font><sz val="11"/><color rgb="FF5A6773"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
    <font><sz val="11"/><color rgb="FF8A5A00"/><name val="Calibri"/></font>
  </fonts>
  <fills count="5">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF1F3A5F"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFF2F5F8"/><bgColor indexed="64"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFDCE4EC"/><bgColor indexed="64"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFD0D7DE"/></left><right style="thin"><color rgb="FFD0D7DE"/></right>
      <top style="thin"><color rgb="FFD0D7DE"/></top><bottom style="thin"><color rgb="FFD0D7DE"/></bottom><diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="8">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
    <xf numFmtId="0" fontId="2" fillId="0" borderId="0" xfId="0" applyFont="1"/>
    <xf numFmtId="0" fontId="3" fillId="0" borderId="0" xfId="0" applyFont="1"/>
    <xf numFmtId="0" fontId="4" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="center"/></xf>
    <xf numFmtId="0" fontId="1" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="top" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="5" fillId="0" borderId="1" xfId="0" applyFont="1" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
    <xf numFmtId="0" fontId="1" fillId="4" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf>
  </cellXfs>
  <cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""

_CONTENT_TYPES = u"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>"""

_ROOT_RELS = u"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

_WORKBOOK_RELS = u"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""


def _esc(text):
    text = u"{}".format(text)
    text = u"".join(c for c in text if c in u"\n\t" or ord(c) >= 32)  # XML can't hold control characters
    return (text.replace(u"&", u"&amp;").replace(u"<", u"&lt;")
                .replace(u">", u"&gt;").replace(u'"', u"&quot;"))


def _lines_needed(text, width):
    """Estimate how many lines a wrapped cell needs, so the row is tall enough when Excel opens it."""
    usable = max(10, width - 2)
    return sum(max(1, int(math.ceil(len(part) / float(usable)))) for part in u"{}".format(text).split(u"\n"))


class Sheet(object):
    def __init__(self, name="Transmittal"):
        self.name = name
        self._rows = []      # (cells [(text, style)], height or None)
        self._merges = []

    # --- building blocks ---------------------------------------------------

    def title(self, text):
        self._merged(text, _TITLE, 26)

    def subtitle(self, text):
        self._merged(text, _SUBTITLE, None)

    def section(self, text):
        self.blank()
        self._merged(text, _SECTION, 20)

    def row(self, label, value, warn=False):
        if isinstance(value, (list, tuple)):
            value = u"\n".join(u"{}".format(v) for v in value) or u"none"
        self._rows.append(([(label, _LABEL), (value, _WARN if warn else _VALUE)], self._height(label, value)))

    def table_header(self, left, right):
        self._rows.append(([(left, _HEAD), (right, _HEAD)], None))

    def blank(self):
        self._rows.append(([], None))

    # --- output -------------------------------------------------------------

    def _merged(self, text, style, height):
        self._rows.append(([(text, style), (u"", style)], height))
        self._merges.append(len(self._rows))

    def _height(self, label, value):
        lines = max(_lines_needed(label, COL_WIDTHS[0]), _lines_needed(value, COL_WIDTHS[1]))
        return None if lines <= 1 else lines * LINE_HEIGHT + 3

    def _sheet_xml(self):
        out = [u'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
               u'<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
               u'<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>',
               u'<sheetViews><sheetView workbookViewId="0" showGridLines="0"/></sheetViews>',
               u'<sheetFormatPr defaultRowHeight="15"/>',
               u'<cols>']
        for i, w in enumerate(COL_WIDTHS, 1):
            out.append(u'<col min="{0}" max="{0}" width="{1}" customWidth="1"/>'.format(i, w))
        out.append(u'</cols><sheetData>')
        for r, (cells, height) in enumerate(self._rows, 1):
            attrs = u' ht="{}" customHeight="1"'.format(height) if height else u""
            out.append(u'<row r="{}"{}>'.format(r, attrs))
            for c, (text, style) in enumerate(cells):
                ref = u"{}{}".format(u"AB"[c], r)
                out.append(u'<c r="{}" s="{}" t="inlineStr"><is><t xml:space="preserve">{}</t></is></c>'.format(
                    ref, style, _esc(text)))
            out.append(u'</row>')
        out.append(u'</sheetData>')
        if self._merges:
            out.append(u'<mergeCells count="{}">'.format(len(self._merges)))
            out.extend(u'<mergeCell ref="A{0}:B{0}"/>'.format(r) for r in self._merges)
            out.append(u'</mergeCells>')
        out.append(u'<pageMargins left="0.5" right="0.5" top="0.6" bottom="0.6" header="0.3" footer="0.3"/>')
        out.append(u'<pageSetup paperSize="9" orientation="portrait" fitToWidth="1" fitToHeight="0"/>')
        out.append(u'</worksheet>')
        return u"".join(out)

    def _workbook_xml(self):
        return (u'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                u'<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                u'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
                u'<sheets><sheet name="{}" sheetId="1" r:id="rId1"/></sheets></workbook>').format(_esc(self.name[:31]))

    def save(self, path):
        parts = [
            ("[Content_Types].xml", _CONTENT_TYPES),
            ("_rels/.rels", _ROOT_RELS),
            ("xl/workbook.xml", self._workbook_xml()),
            ("xl/_rels/workbook.xml.rels", _WORKBOOK_RELS),
            ("xl/styles.xml", _STYLES),
            ("xl/worksheets/sheet1.xml", self._sheet_xml()),
        ]
        stream = FileStream(path, FileMode.Create)
        try:
            archive = ZipArchive(stream, ZipArchiveMode.Create)
            try:
                for name, xml in parts:
                    writer = StreamWriter(archive.CreateEntry(name).Open(), UTF8Encoding(False))
                    try:
                        writer.Write(xml)
                    finally:
                        writer.Dispose()
            finally:
                archive.Dispose()
        finally:
            stream.Dispose()
        return path
