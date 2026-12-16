# -*- coding: utf-8 -*-
"""The Export window (tick sheets, views, schedules; choose outputs and names) and the done window."""
import json
import os

from pyrevit import forms, script
from System.Windows import FontWeights, TextTrimming, Thickness, VerticalAlignment, Visibility
from System.Windows.Controls import Border, CheckBox, Grid, TextBlock
from System.Windows.Input import Keyboard, ModifierKeys

import bonneytools
from bonneytools import theme, winsize
from bonneytools.columns import Columns
from sheetexport import (IMAGE_CHOICES, OLD_CHOICES, PDF_CHOICES, REVIT_DEFAULT_DWG, SCHEDULE_CHOICES, advanced, collect, names,
                         run, storage)
from transmittal.dialog import _reveal
from transmittal.log import _duration

_HERE = os.path.dirname(__file__)
XAML = os.path.join(_HERE, "ExportWindow.xaml")
DONE_XAML = os.path.join(_HERE, "DoneWindow.xaml")
ADVANCED_XAML = os.path.join(_HERE, "AdvancedWindow.xaml")
ICONS = os.path.join(bonneytools.EXT_ROOT, "BAD Tools.tab", "Handover.panel", "Export.pushbutton")

SHEETS, VIEWS, SCHEDULES = 0, 1, 2
_TABS = ("Sheets", "Views", "Schedules")
_HEADS = (["Number", "Name", "Sheet set", "Rev", "Size"], ["Type", "Name", "Sheet", "Scale"], ["Name", "On sheets"])
_WIDTHS = ([26, 120, None, 90, 36, 34], [26, 90, None, 90, 50], [26, None, 120])   # None = takes the rest
_NO_NAME = u"(choose)"
_NO_NAMING = u"(saved names)"
_3D = u"3D View"
_ORDER = ("PDF", "DWG", "Image", "Excel", "CSV")
ALL_SETS, NO_SET, ANY_REV = u"All sets", u"In no set", u"Any revision"
ALL_TYPES, ALL_VIEWS, OFF_SHEET, ON_SHEET = u"All view types", u"All views", u"Not on a sheet", u"On a sheet"
DEFAULT_SHEET = u"{Sheet Number}-{Sheet Name}-{Current Revision}"
DEFAULT_VIEW = u"{View Name}"


def _visible(flag):
    return Visibility.Visible if flag else Visibility.Collapsed


def _fill(combo, values, selected=None):
    combo.Items.Clear()
    for v in values:
        combo.Items.Add(v)
    combo.SelectedItem = selected if selected in values else (values[0] if values else None)


class ExportWindow(forms.WPFWindow):
    def __init__(self, doc):
        self._ready = False   # XAML events fire while it loads
        forms.WPFWindow.__init__(self, theme.load(XAML, ICONS), literal_string=True)
        self.doc = doc
        self.job = None
        self._config = script.get_config()
        self.project = collect.project_values(doc)
        self.items = (collect.sheets(doc), collect.views(doc), collect.schedules(doc))
        self.by_uid = dict((i.uid, i) for group in self.items for i in group)
        self.ticked = set()
        self.rows = {}            # uid -> (row Grid, CheckBox)
        self._last_click = {}     # tab -> index of the last ticked row, for Shift-click
        self.tab = SHEETS
        self.patterns = [DEFAULT_SHEET, DEFAULT_VIEW]
        self.advanced = advanced.clean(None)
        self.col_widths = self._load_json("column_widths", [])
        if len(self.col_widths) != 3 or [len(w) for w in self.col_widths] != [len(w) for w in _WIDTHS]:
            self.col_widths = [list(w) for w in _WIDTHS]
        self.namings = self._load_json("namings", {})   # per user, any project: name -> [sheet, view pattern]
        self.cols = None
        try:
            self.sets = storage.load(doc)
        except Exception:
            self.sets = {}

        _fill(self.pdf_combo, PDF_CHOICES)
        _fill(self.dwg_combo, collect.dwg_setups(doc) + [REVIT_DEFAULT_DWG])
        _fill(self.image_combo, IMAGE_CHOICES)
        _fill(self.sched_combo, SCHEDULE_CHOICES)
        self.pdf_check.IsChecked = True
        sheet_params = sorted(set(collect.element_values(self.items[SHEETS][0].element))) if self.items[SHEETS] else []
        _fill(self.group_combo, [run.SHEET_SET] + sheet_params)
        self.folder_box.Text = self._config.get_option("last_folder", "")
        self._apply(self._remembered())
        self._fill_sets(None)
        self._fill_namings(None)
        self._ready = True
        self._show_tab(SHEETS)
        winsize.remember(self, "export", [self.list_scroll])

    # --- remembered settings ---------------------------------------------------------------

    def _load_json(self, key, default):
        try:
            value = json.loads(self._config.get_option(key, ""))
            return value if isinstance(value, type(default)) else default
        except ValueError:
            return default

    def _remembered(self):
        return self._load_json("last_settings", {})

    def _save_config(self):
        self._config.column_widths = json.dumps(self.col_widths)
        self._config.namings = json.dumps(self.namings)
        script.save_config()

    def _settings(self, with_ticks):
        s = {"pdf": bool(self.pdf_check.IsChecked), "pdf_choice": self.pdf_combo.SelectedItem,
             "dwg": bool(self.dwg_check.IsChecked), "dwg_setup": self.dwg_combo.SelectedItem,
             "image": bool(self.image_check.IsChecked), "image_choice": self.image_combo.SelectedItem,
             "sched": bool(self.sched_check.IsChecked), "sched_choice": self.sched_combo.SelectedItem,
             "combine": self._combine(), "group_by": self.group_combo.SelectedItem,
             "sheet_pattern": self.patterns[0], "view_pattern": self.patterns[1],
             "per_format": bool(self.per_format_check.IsChecked), "advanced": dict(self.advanced)}
        if with_ticks:
            s["ticked"] = sorted(self.ticked)
        return s

    def _apply(self, s):
        for check, combo, key in ((self.pdf_check, self.pdf_combo, "pdf"), (self.dwg_check, self.dwg_combo, "dwg"),
                                  (self.image_check, self.image_combo, "image"),
                                  (self.sched_check, self.sched_combo, "sched")):
            if key in s:
                check.IsChecked = bool(s[key])
        for combo, key in ((self.pdf_combo, "pdf_choice"), (self.dwg_combo, "dwg_setup"),
                           (self.image_combo, "image_choice"), (self.sched_combo, "sched_choice"),
                           (self.group_combo, "group_by")):
            value = OLD_CHOICES.get(s.get(key), s.get(key))
            if value in list(combo.Items):
                combo.SelectedItem = value
        {run.ONE: self.combine_one, run.GROUP: self.combine_group}.get(
            s.get("combine"), self.combine_each).IsChecked = True
        self._set_patterns(s.get("sheet_pattern") or DEFAULT_SHEET, s.get("view_pattern") or DEFAULT_VIEW)
        self.per_format_check.IsChecked = s.get("per_format", True)
        self.advanced = advanced.clean(s.get("advanced"))
        self.advanced_text.Text = advanced.summary(self.advanced)
        if "ticked" in s:
            self.ticked = set(u for u in s["ticked"] if u in self.by_uid)  # items deleted since are dropped

    def _combine(self):
        if self.combine_one.IsChecked:
            return run.ONE
        return run.GROUP if self.combine_group.IsChecked else run.EACH

    # --- export sets -----------------------------------------------------------------------

    def _fill_sets(self, selected):
        self._ready, ready = False, self._ready
        _fill(self.set_combo, [_NO_NAME] + sorted(self.sets, key=lambda n: n.lower()), selected or _NO_NAME)
        self._ready = ready
        named = self.set_combo.SelectedItem != _NO_NAME
        self.save_button.IsEnabled = named
        self.delete_button.IsEnabled = named

    def pick_set(self, sender, args):
        if not self._ready:
            return
        name = self.set_combo.SelectedItem
        named = name not in (None, _NO_NAME)
        self.save_button.IsEnabled = named
        self.delete_button.IsEnabled = named
        if named:
            self._ready = False
            self._apply(self.sets[name])
            self._ready = True
            self._show_tab(self.tab)

    def _store(self, selected):
        try:
            storage.save(self.doc, self.sets)
        except Exception as ex:
            forms.alert(u"The export set couldn't be saved in the model.\n\n{}".format(ex), title="Export")
            return
        self._fill_sets(selected)

    def save_set(self, sender, args):
        name = self.set_combo.SelectedItem
        if name in (None, _NO_NAME):
            return self.save_new_set(sender, args)
        self.sets[name] = self._settings(True)
        self._store(name)

    def save_new_set(self, sender, args):
        name = forms.ask_for_string(prompt="Name for this export set, e.g. Stage 4 Tender issue",
                                    title="Save export set")
        name = (name or u"").strip()
        if not name:
            return
        if name in self.sets and not forms.alert(u"Replace the export set \"{}\"?".format(name), yes=True, no=True):
            return
        self.sets[name] = self._settings(True)
        self._store(name)

    def delete_set(self, sender, args):
        name = self.set_combo.SelectedItem
        if name in self.sets and forms.alert(u"Delete the export set \"{}\"?".format(name), yes=True, no=True):
            del self.sets[name]
            self._store(None)

    # --- the lists -------------------------------------------------------------------------

    def show_tab(self, sender, args):
        self._show_tab(int(sender.Tag))

    def _show_tab(self, tab):
        self.tab = tab
        self._ready, ready = False, self._ready
        for i in range(3):
            button, text = getattr(self, "tab{}".format(i)), getattr(self, "tab{}_text".format(i))
            on = i == tab
            button.BorderThickness = Thickness(0, 0, 0, 2 if on else 1)
            button.SetResourceReference(Border.BorderBrushProperty, "Accent" if on else "Border")
            text.SetResourceReference(TextBlock.ForegroundProperty, "AccentText" if on else "Muted")
        items = self.items[tab]
        if tab == SHEETS:
            sets = sorted(set(s for i in items for s in i.sets))
            _fill(self.filter1, [ALL_SETS] + sets + ([NO_SET] if any(not i.sets for i in items) else []))
            _fill(self.filter2, [ANY_REV] + sorted(set(i.revision for i in items if i.revision)))
            self.search_hint.Text = u"Search number or name"
        elif tab == VIEWS:
            _fill(self.filter1, [ALL_TYPES] + sorted(set(i.view_type for i in items)))
            _fill(self.filter2, [OFF_SHEET, ALL_VIEWS, ON_SHEET])
            self.search_hint.Text = u"Search view name"
        else:
            self.search_hint.Text = u"Search schedule name"
        self.filter1.Visibility = self.filter2.Visibility = _visible(tab != SCHEDULES)
        self.search_box.Text = u""
        self.cols = Columns(self.col_widths[tab], on_change=lambda w, tab=tab: self.col_widths.__setitem__(tab, w))
        head = self._row(_HEADS[tab], None)
        self.cols.grips(head, self.FindResource("ColumnGrip"))
        self.list_head.Child = head
        self.rows_panel.Children.Clear()
        self.rows = {}
        for item in items:
            self.rows_panel.Children.Add(self._row(item.cells, item))
        self._ready = ready
        self.filter_rows()

    def _row(self, cells, item):
        grid = self.cols.add(Grid())
        grid.Margin = Thickness(10, 6, 10, 6) if item is None else Thickness(10, 3, 10, 3)
        check = CheckBox()
        check.VerticalAlignment = VerticalAlignment.Center
        if item is None:
            check.Click += self._tick_header
            check.ToolTip = u"Tick or untick the rows shown"
        else:
            check.IsChecked = item.uid in self.ticked
            check.Tag = item.uid
            check.Click += self._tick_row
            self.rows[item.uid] = (grid, check)
        grid.Children.Add(check)
        for i, text in enumerate(cells, 1):
            tb = TextBlock()
            tb.Text = text
            tb.TextTrimming = TextTrimming.CharacterEllipsis
            tb.ToolTip = text if text and len(text) > 30 else None
            tb.VerticalAlignment = VerticalAlignment.Center
            tb.Margin = Thickness(0, 0, 6, 0)
            Grid.SetColumn(tb, i)
            if item is None:
                tb.FontWeight = FontWeights.SemiBold
                tb.SetResourceReference(TextBlock.ForegroundProperty, "Muted")
            elif i >= 3:
                tb.SetResourceReference(TextBlock.ForegroundProperty, "Muted")
            grid.Children.Add(tb)
        if item is not None:
            grid.MouseLeftButtonUp += lambda s, a, c=check: self._click_row_text(c, a)
        return grid

    def _click_row_text(self, check, args):
        if args.OriginalSource is check:
            return
        check.IsChecked = not check.IsChecked
        self._tick_row(check, None)

    def _visible_rows(self):
        """(uid, CheckBox) of the rows shown in this tab, top to bottom."""
        shown = []
        for item in self.items[self.tab]:
            grid, check = self.rows[item.uid]
            if grid.Visibility == Visibility.Visible:
                shown.append((item.uid, check))
        return shown

    def _tick_row(self, sender, args):
        shown = self._visible_rows()
        uids = [uid for uid, _ in shown]
        index = uids.index(sender.Tag) if sender.Tag in uids else None
        last = self._last_click.get(self.tab)
        if Keyboard.Modifiers & ModifierKeys.Shift and index is not None and last is not None and last < len(shown):
            lo, hi = min(index, last), max(index, last)
            for uid, check in shown[lo:hi + 1]:
                check.IsChecked = sender.IsChecked
                self._set_tick(uid, bool(sender.IsChecked))
        else:
            self._set_tick(sender.Tag, bool(sender.IsChecked))
        self._last_click[self.tab] = index
        self.update_summary()

    def _set_tick(self, uid, on):
        if on:
            self.ticked.add(uid)
            item = self.by_uid[uid]
            if item.kind == collect.SHEET:   # its schedules come with it
                self.ticked.update(u for u in item.schedules if u in self.by_uid)
        else:
            self.ticked.discard(uid)

    def _tick_header(self, sender, args):
        self._tick_shown(bool(sender.IsChecked))

    def tick_all(self, sender, args):
        self._tick_shown(True)

    def tick_none(self, sender, args):
        self._tick_shown(False)

    def _tick_shown(self, on):
        for uid, check in self._visible_rows():
            check.IsChecked = on
            self._set_tick(uid, on)
        self.update_summary()

    def filter_rows(self, *args):
        if not self._ready:
            return
        self.search_hint.Visibility = _visible(not self.search_box.Text)
        words = self.search_box.Text.lower().split()
        f1, f2 = self.filter1.SelectedItem, self.filter2.SelectedItem
        for item in self.items[self.tab]:
            show = all(w in item.search for w in words)
            if self.tab == SHEETS:
                show = show and (f1 in (None, ALL_SETS) or (f1 == NO_SET and not item.sets) or f1 in item.sets)
                show = show and (f2 in (None, ANY_REV) or item.revision == f2)
            elif self.tab == VIEWS:
                show = show and (f1 in (None, ALL_TYPES) or item.view_type == f1)
                show = show and (f2 in (None, ALL_VIEWS) or bool(item.on_sheet) == (f2 == ON_SHEET))
            self.rows[item.uid][0].Visibility = _visible(show)
        self.update_summary()

    # --- names -----------------------------------------------------------------------------

    def _set_patterns(self, sheet, view):
        self.patterns = [sheet, view]
        self.sheet_pattern_box.Text, self.view_pattern_box.Text = sheet, view

    def pattern_changed(self, sender, args):
        if self._ready:
            self.patterns[int(sender.Tag)] = sender.Text
            self.update_summary()

    def _sample(self, kind_index):
        ticked = [i for i in self.items[kind_index] if i.uid in self.ticked]
        return (ticked or list(self.items[kind_index]) or [None])[0]

    def add_param(self, sender, args):
        """Pick one or more parameters; they go in at the cursor, joined with "-", in the order of the list."""
        box = self.sheet_pattern_box if int(sender.Tag) == 0 else self.view_pattern_box
        kinds = (SHEETS,) if int(sender.Tag) == 0 else (VIEWS, SCHEDULES)
        params = set(self.project)
        for kind in kinds:
            sample = self._sample(kind)
            if sample is not None:
                params.update(sample.values(self.project))
        chosen = forms.SelectFromList.show(sorted(params, key=lambda n: n.lower()) + [names.DATE],
                                           title="Add to the file name (tick one or more)", button_name="Add",
                                           multiselect=True)
        if not chosen:
            return
        at = box.CaretIndex
        piece = names.join_pieces(box.Text[:at], chosen, box.Text[at:])
        box.Text = box.Text[:at] + piece + box.Text[at:]
        box.CaretIndex = at + len(piece)
        box.Focus()

    # --- saved file names (per user, for every project) -------------------------------------

    def _fill_namings(self, selected):
        self._ready, ready = False, self._ready
        _fill(self.naming_combo, [_NO_NAMING] + sorted(self.namings, key=lambda n: n.lower()), selected or _NO_NAMING)
        self._ready = ready
        self.naming_delete.IsEnabled = self.naming_combo.SelectedItem != _NO_NAMING

    def pick_naming(self, sender, args):
        if not self._ready:
            return
        name = self.naming_combo.SelectedItem
        self.naming_delete.IsEnabled = name not in (None, _NO_NAMING)
        if name in self.namings:
            self._set_patterns(*self.namings[name])
            self.update_summary()

    def save_naming(self, sender, args):
        current = self.naming_combo.SelectedItem
        name = forms.ask_for_string(default=current if current in self.namings else u"",
                                    prompt="Name for these file names, e.g. ABC ISO 19650", title="Save file names")
        name = (name or u"").strip()
        if not name:
            return
        if name in self.namings and name != current and not forms.alert(
                u"Replace the saved file names \"{}\"?".format(name), yes=True, no=True):
            return
        self.namings[name] = list(self.patterns)
        self._save_config()
        self._fill_namings(name)

    def delete_naming(self, sender, args):
        name = self.naming_combo.SelectedItem
        if name in self.namings and forms.alert(u"Delete the saved file names \"{}\"?".format(name), yes=True, no=True):
            del self.namings[name]
            self._save_config()
            self._fill_namings(None)

    def _preview(self):
        lines = []
        sample = self._sample(SHEETS)
        if sample is not None:
            values = sample.values(self.project)
            lines.append(u"Sheet:  " + (names.render(self.patterns[0], values) or u"(empty)"))
            if self._combine() != run.EACH:
                group = (sample.sets[0] if sample.sets else u"Other") if (
                    self.group_combo.SelectedItem == run.SHEET_SET) else values.get(self.group_combo.SelectedItem, u"")
                if self._combine() == run.ONE:
                    group = self.set_combo.SelectedItem if self.set_combo.SelectedItem != _NO_NAME else u"Combined"
                lines.append(u"Combined PDF:  " + names.group_name(self.patterns[0], values, group or u"Other"))
        for kind, word in ((VIEWS, u"View"), (SCHEDULES, u"Schedule")):
            sample = self._sample(kind)
            if sample is not None:
                lines.append(u"{}:  {}".format(word, names.render(self.patterns[1], sample.values(self.project)) or u"(empty)"))
        lines.append(u"Pieces in { } are parameters; one missing from a sheet or view is left out. {Date} is today.")
        self.preview_text.Text = u"\n".join(lines)

    # --- summary and export ----------------------------------------------------------------

    def _ticked(self, tab):
        return [i for i in self.items[tab] if i.uid in self.ticked]

    def _job(self):
        job = run.Job()
        job.sheets, job.views, job.schedules = self._ticked(SHEETS), self._ticked(VIEWS), self._ticked(SCHEDULES)
        s = self._settings(False)
        job.pdf, job.pdf_choice = s["pdf"], s["pdf_choice"]
        job.dwg, job.dwg_setup = s["dwg"], s["dwg_setup"]
        job.image, job.image_choice = s["image"], s["image_choice"]
        job.sched, job.sched_choice = s["sched"], s["sched_choice"]
        job.combine, job.group_by = s["combine"], s["group_by"] or run.SHEET_SET
        job.sheet_pattern, job.view_pattern = self.patterns
        job.folder, job.per_format = self.folder_box.Text.strip(), s["per_format"]
        job.set_name = self.set_combo.SelectedItem if self.set_combo.SelectedItem != _NO_NAME else u""
        job.advanced = dict(self.advanced)
        return job

    def update_summary(self, *args):
        if not self._ready:
            return
        job = self._job()
        for i in range(3):
            getattr(self, "tab{}_text".format(i)).Text = u"{}  {}".format(_TABS[i], len(self._ticked(i)))
        self.sched_note.Text = u"  ({} ticked)".format(len(job.schedules))
        drawings = len(job.sheets) + len(job.views)
        parts = []
        if job.pdf and drawings:
            n = len(run.pdf_files(job, self.project))
            parts.append(u"{} PDF{}".format(n, "" if n == 1 else "s"))
        if job.dwg and drawings:
            parts.append(u"{} DWG{}".format(drawings, "" if drawings == 1 else "s"))
        if job.image and drawings:
            parts.append(u"{} image{}".format(drawings, "" if drawings == 1 else "s"))
        if job.sched and job.schedules:
            n = 1 if job.sched_choice == SCHEDULE_CHOICES[0] else len(job.schedules)
            parts.append(u"{} {} file{}".format(n, "CSV" if "CSV" in job.sched_choice else "Excel", "" if n == 1 else "s"))
        what = []
        for count, word in ((len(job.sheets), "sheet"), (len(job.views), "view"), (len(job.schedules), "schedule")):
            if count:
                what.append(u"{} {}{}".format(count, word, "" if count == 1 else "s"))
        self.summary_text.Text = (u"{} → {}".format(u" + ".join(what), u", ".join(parts)) if what and parts
                                  else u"Tick what to export, and at least one output.")
        self.export_button.IsEnabled = bool(parts)
        total = (drawings if (job.pdf or job.dwg or job.image) else 0) + (len(job.schedules) if job.sched else 0)
        self.export_button.Content = u"Export {} item{}".format(total, "" if total == 1 else "s") if parts else u"Export"
        self._preview()

    def open_advanced(self, sender, args):
        window = AdvancedWindow(self.advanced)
        window.Owner = self
        window.ShowDialog()
        if window.result is not None:
            self.advanced = window.result
            self.advanced_text.Text = advanced.summary(self.advanced)

    def browse(self, sender, args):
        folder = forms.pick_folder()
        if folder:
            self.folder_box.Text = folder

    def cancel(self, sender, args):
        self._save_config()
        self.Close()

    def export(self, sender, args):
        job = self._job()
        if not job.folder:
            forms.alert("Choose a folder to save to.", title="Export")
            return
        try:
            if not os.path.isdir(job.folder):
                os.makedirs(job.folder)
        except OSError as ex:
            forms.alert(u"That folder can't be used:\n{}\n\n{}".format(job.folder, ex), title="Export")
            return
        heavy = [i for i in job.views if i.view_type == _3D]
        if heavy and (job.pdf or job.dwg or job.image):
            answer = forms.alert(
                u"{} 3D view{} ticked. In a large model one 3D view can take many minutes, and Revit shows "
                u"\"Not Responding\" until it's done (Cancel stops between files, not part-way).".format(
                    len(heavy), " is" if len(heavy) == 1 else "s are"),
                title="Export", options=[u"Leave 3D views out", u"Export them too"])
            if not answer:
                return
            if answer == u"Leave 3D views out":
                for item in heavy:
                    self.ticked.discard(item.uid)
                job.views = [i for i in job.views if i.view_type != _3D]
                if not (job.sheets or job.views or (job.sched and job.schedules)):
                    self._show_tab(self.tab)
                    return
        self._config.last_folder = job.folder
        self._config.last_settings = json.dumps(self._settings(False))
        self._save_config()
        self.job = job
        self.Close()


def show(doc):
    window = ExportWindow(doc)
    window.ShowDialog()
    return window.job, window.project


class AdvancedWindow(forms.WPFWindow):
    """Paper, position, scale, quality, image size, DWG version. `result` is the new settings, or None if cancelled."""

    def __init__(self, settings):
        forms.WPFWindow.__init__(self, theme.load(ADVANCED_XAML, ICONS), literal_string=True)
        self.result = None
        self._combos = ((self.paper_combo, advanced.PAPER, "paper"),
                        (self.orientation_combo, advanced.ORIENTATION, "orientation"),
                        (self.vector_combo, advanced.VECTOR, "vector_dpi"), (self.raster_combo, advanced.RASTER, "raster"),
                        (self.direction_combo, advanced.DIRECTION, "image_direction"),
                        (self.dwg_version_combo, advanced.DWG_VERSION, "dwg_version"))
        self._checks = ("hide_crop", "hide_scope", "hide_planes", "hide_tags", "thin_halftone")
        self._show(advanced.clean(settings))

    def _show(self, s):
        for combo, choices, key in self._combos:
            _fill(combo, [label for _, label in choices], advanced.label(choices, s[key]))
        for key in self._checks:
            getattr(self, key).IsChecked = s[key]
        (self.place_center if s["placement"] == "Center" else self.place_corner).IsChecked = True
        (self.zoom_fit if s["zoom"] == "FitToPage" else self.zoom_pct).IsChecked = True
        (self.image_fit if s["image_fit"] else self.image_actual).IsChecked = True
        (self.coords_shared if s["dwg_shared"] else self.coords_internal).IsChecked = True
        (self.dwg_xrefs if s["dwg_xrefs"] else self.dwg_merged).IsChecked = True
        self.zoom_box.Text = str(s["zoom_percent"])
        self.pixels_box.Text = str(s["image_pixels"])
        self.option_changed(None, None)

    def option_changed(self, sender, args):
        self.zoom_box.IsEnabled = bool(self.zoom_pct.IsChecked)
        self.pixels_box.IsEnabled = self.direction_combo.IsEnabled = bool(self.image_fit.IsChecked)

    def _read(self):
        s = {}
        for combo, choices, key in self._combos:
            s[key] = dict((label, value) for value, label in choices).get(combo.SelectedItem)
        for key in self._checks:
            s[key] = bool(getattr(self, key).IsChecked)
        s["placement"] = "Center" if self.place_center.IsChecked else "LowerLeft"
        s["zoom"] = "FitToPage" if self.zoom_fit.IsChecked else "Zoom"
        s["zoom_percent"] = self.zoom_box.Text.strip().rstrip("%")
        s["image_fit"] = bool(self.image_fit.IsChecked)
        s["image_pixels"] = self.pixels_box.Text.strip()
        s["dwg_shared"] = bool(self.coords_shared.IsChecked)
        s["dwg_xrefs"] = bool(self.dwg_xrefs.IsChecked)
        return advanced.clean(s)   # a typo in a number box falls back to the standard value

    def reset(self, sender, args):
        self._show(advanced.clean(None))

    def done(self, sender, args):
        self.result = self._read()
        self.Close()

    def cancel(self, sender, args):
        self.Close()


class DoneWindow(forms.WPFWindow):
    def __init__(self, result):
        forms.WPFWindow.__init__(self, theme.load(DONE_XAML, ICONS), literal_string=True)
        self.result = result
        made = sum(result.counts.values())
        self.head_text.Text = u"Export finished" if not result.failures else (
            u"Finished, with {} problem{}".format(len(result.failures), "" if len(result.failures) == 1 else "s"))
        if result.failures and not made:
            self.head_text.Text = u"Nothing was exported"
        if result.failures:
            self.head_glyph.Text = u""
            self.head_glyph.SetResourceReference(TextBlock.ForegroundProperty, "WarnText")
        self.counts_text.Text = u"  ·  ".join(u"{} {}".format(result.counts[k], k) for k in _ORDER if k in result.counts) or u"No files"
        self.where_text.Text = u"{}\nTook {}".format(result.folder, _duration(result.seconds))
        if result.failures:
            shown = result.failures[:4]
            more = len(result.failures) - len(shown)
            self.warn_text.Text = u"\n".join(u"• " + f for f in shown) + (
                u"\n…and {} more.".format(more) if more else u"")
            self.warn_box.Visibility = Visibility.Visible
        self.Loaded += lambda sender, args: _reveal(self.done_head, 250, grow=0.9)

    def open_folder(self, sender, args):
        os.startfile(self.result.folder)
        self.Close()

    def close(self, sender, args):
        self.Close()


def show_done(result):
    DoneWindow(result).ShowDialog()
