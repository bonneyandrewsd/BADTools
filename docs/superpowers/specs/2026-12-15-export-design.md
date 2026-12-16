# Export: sheets, views and schedules to PDF, DWG, images and Excel/CSV

Approved by the owner on 2026-12-15 from the mockups `docs/ui-preview/export-*.png`.

## Why
Issuing drawings each revision: pick what goes out, tick the formats, get files already named from
parameters (office ISO 19650 names), without renaming by hand. Revit names PDFs from parameters but not DWGs,
and exports schedules only as text.

## What the owner sees (Handover ▸ Export, open project only)
- **Export set** row: pick, Save, Save as new, Delete. A set remembers the ticked sheets, views and schedules,
  the outputs, combine choice and both name patterns. Stored **in the model** (Extensible Storage), so colleagues get
  them after a sync. Saving changes the model (one small element).
- **Left, three tabs** with ticked counts: Sheets (search, sheet set filter, current revision filter; columns
  number, name, sheet set, rev, size), Views (search, view type, on/not on a sheet; columns type, name, sheet, scale),
  Schedules (search; columns name, on sheets). All / None tick the visible rows; Shift-click ticks a range.
  Ticking a sheet ticks the schedules placed on it.
- **Outputs** for everything ticked: PDF (colour / black and white / grey, vector, or colour raster), DWG (a saved
  Revit DWG setup, or Revit's defaults), Image (PNG or JPG, 150 or 300 dpi), Schedules (Excel one workbook,
  Excel one file each, CSV one file each).
- **Combine** (PDF only): one file per sheet or view / everything in one PDF / one PDF per group, grouped by
  sheet set or any sheet parameter. Ticked views form a group "Views"; a sheet in several sets goes in each.
- **File names**: one pattern for sheets, one for views and schedules, typed as text with `{Parameter Name}` pieces
  (+ Add parameter lists the parameters of the first ticked item and Project Information; `{Date}` = today
  YYYYMMDD). Live preview. Characters Windows refuses are removed; an empty piece leaves no doubled or trailing
  separators; duplicate names get " (2)". Group/combined PDFs use the sheet pattern with `{Sheet Number}` replaced by
  the group name (the set name, or "Combined" for one PDF); if the pattern has no `{Sheet Number}`, the group name
  is added at the end.
- **Save to** folder (remembered per user) and "a folder for each format".
- Footer: what will be made; Export button counts items. Progress bar with Cancel. Done window: files made per
  format, failures with reasons (first 4, then a count), Open folder.

## Rules
- Exports never change the model. DWG `.pcp` files Revit writes next to each DWG are deleted (only ones it made).
- PDF: Revit's own exporter (no printer), paper size from the sheet, crop boundaries, scope boxes, reference planes
  and unreferenced tags hidden. Each separate PDF is a one-view "combined" export so it gets our name.
- DWG: one file per sheet or view, `MergedViews` on (no xref files). Revit can't merge sheets into one DWG.
- Images: Revit names them itself (`<path> - Sheet - A-1000 - Name.png`); they are renamed to our name.
- Schedules: cell text as Revit shows it (header + body), empty rows dropped, written with the Transmittal's
  `.xlsx` writer (one tab per schedule) or as UTF-8 CSV that Excel opens.
- One item failing doesn't stop the rest; the done window lists it.

## Approaches considered
1. **One window, tick items then outputs (chosen)**: matches how the owner thinks ("pick the sheets, then decide").
2. One button per format: simpler code, but the same sheet list picked three times.
3. Revit's own PDF naming rules: PDF only; DWG and Excel still unnamed.

## Builder calls (not asked)
- Name editor is a text box with `{…}` pieces instead of the mockup's coloured chips (same result, far less code).
- The Views list shows the sheet a view is on instead of a browser folder (Revit has no API for browser folders).
- Package `lib/sheetexport/`, button `Handover.panel/Export.pushbutton`, `context: doc-project`.
