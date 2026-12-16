# -*- coding: utf-8 -*-
"""The Param window, in one of three modes (ADR-003):

- PROJECT:      bind shared parameters to categories in a project
- FAMILY:       the family editor is open; add shared parameters to this family
- ADD_TO_FAMS:  from a project; add shared parameters to the families you tick

Left: every parameter in the shared parameter file, selectable with Ctrl/Shift.
Right: categories (project) or families (add to families), then Instance/Type and
properties group for the selected rows.

Rows are built in code (no WPF data binding to IronPython objects, which is unreliable).
"""
import os
import traceback

from pyrevit import forms, script
from System.Windows import (FontWeights, TextTrimming, Thickness,
                            VerticalAlignment, Visibility)
from System.Windows.Controls import CheckBox, Grid, ListBoxItem, TextBlock
from System.Windows.Input import Key

import bonneytools
from bonneytools import problem, theme, winsize
from bonneytools.columns import Columns
from param import Cancelled, ParamError, binder, families, project, spfile, status

_HERE = os.path.dirname(__file__)
XAML = os.path.join(_HERE, "ParamWindow.xaml")
_ICONS = os.path.join(bonneytools.EXT_ROOT, "BAD Tools.tab", "Parameters.panel", "SharedParameters.pushbutton")
_WIDTHS = (26, 240, 80, 150, None, 70, 130)  # None = fill; the heading gets them too (drag its lines to resize)

PROJECT, FAMILY, ADD_TO_FAMS = "project", "family", "add_to_families"

_MODE = {
    # mode: (window title, classify function, Load button, Remove button, categories column heading)
    PROJECT: ("Shared Parameters", status.classify, "Load ticked",
              "Remove ticked from project", "Categories"),
    FAMILY: ("Shared Parameters in this family", status.classify_family, "Add ticked to this family",
             "Remove ticked from this family", ""),
    ADD_TO_FAMS: ("Add to Families", status.classify_ready, "Add ticked to ticked families",
                  "Remove ticked from ticked families", ""),
}


def _text(value, colour=None, trim=False):
    tb = TextBlock()
    tb.Text = value
    tb.VerticalAlignment = VerticalAlignment.Center
    if colour:
        tb.SetResourceReference(TextBlock.ForegroundProperty, colour)  # a theme key, e.g. "Muted"
    if trim:
        tb.TextTrimming = TextTrimming.CharacterEllipsis
    return tb


def _heading_item(text, tag):
    item = ListBoxItem()
    item.IsEnabled = False  # can't be selected; Shift-selection skips it
    tb = _text(text, "Text")
    tb.FontWeight = FontWeights.SemiBold
    item.Content = tb
    item.Margin = Thickness(0, 8, 0, 0)
    item.Tag = tag
    return item


class Row(object):
    """One parameter: what the file says, what the user picked, what the project/family has."""

    def __init__(self, sp, choice, bound, clash, classify, mode):
        self.sp = sp
        self.choice = choice
        self.bound = bound
        self.clash = clash
        self.classify = classify
        self.mode = mode
        self.cols = Columns(_WIDTHS)
        self.cols.add(self.head_grid)
        self.cols.grips(self.head_grid, self.FindResource("ColumnGrip"))
        self.extra = False  # in the project but not in the file: can only be removed
        self.status = None
        self.item = None
        self.check = None
        self.in_label = None
        self.status_label = None
        self.cats_label = None
        self.kind_label = None
        self.group_label = None

    def refresh(self):
        self.status = self.classify(self.choice, self.bound, self.clash)
        label, colour = status.LABELS.get(self.status, (self.status, "Text"))
        if self.mode == FAMILY and self.status == status.LOADED:
            label = u"● In this family"
        self.in_label.Text = u"✓" if self.bound is not None else u""
        self.status_label.Text = label
        self.status_label.SetResourceReference(TextBlock.ForegroundProperty, colour)
        self.status_label.ToolTip = self._status_tip()
        if self.mode == PROJECT:
            self.cats_label.Text = self.choice.categories_text or u"—"
            self.cats_label.ToolTip = self.choice.categories_text or "No categories picked yet"
        self.kind_label.Text = self.choice.kind
        self.group_label.Text = self.choice.group
        tickable = self.can_load or self.can_remove
        self.check.IsEnabled = tickable
        if not tickable:
            self.check.IsChecked = False

    @property
    def can_load(self):
        return self.status in status.LOADABLE

    @property
    def can_remove(self):
        """In the project/family already (or, for the families mode, maybe in a family).
        Parameters not in the file are only removable from projects (not from the family editor)."""
        if self.mode == ADD_TO_FAMS:
            return True
        return self.bound is not None and (not self.extra or self.mode == PROJECT)

    @property
    def ticked(self):
        return self.check is not None and bool(self.check.IsChecked) and self.check.IsEnabled

    def _status_tip(self):
        where = "this family" if self.mode == FAMILY else "the project"
        lines = []
        if self.mode == ADD_TO_FAMS:
            lines.append("Each ticked family is checked when it's opened. The report says what was added.")
        elif self.bound is not None:
            on = ""
            if self.mode == PROJECT:
                on = " on: " + (", ".join(sorted(self.bound.categories)) or "nothing")
            lines.append("In {} as {}{}".format(where, "Instance" if self.bound.is_instance else "Type", on))
            if self.mode == PROJECT:
                missing = status.missing_categories(self.choice, self.bound)
                if missing:
                    lines.append("Load will add: " + ", ".join(missing))
            if status.group_differs(self.choice, self.bound):
                lines.append("{} will move it from {} to {} (values are kept).".format(
                    "Load" if self.mode == PROJECT else "Add", self.bound.group, self.choice.group))
            if self.status == status.WRONG_KIND:
                lines.append("Param won't switch Instance/Type.")
        else:
            lines.append("Not in {} yet.".format(where))
        if self.extra:
            lines.append("Not in this shared parameter file: often an old parameter, or a duplicate of one "
                         "with the same name." + (" Remove ticked deletes it." if self.mode == PROJECT else ""))
        if self.clash and self.mode != ADD_TO_FAMS:
            lines.append("{} already has a different parameter with this name.".format(where.capitalize()))
        return "\n".join(lines)


class ParamWindow(forms.WPFWindow):
    def __init__(self, doc, app, mode, uidoc=None):
        forms.WPFWindow.__init__(self, theme.load(XAML, _ICONS), literal_string=True)
        self.doc = doc
        self.app = app
        self.uidoc = uidoc
        self.mode = mode
        self.title, self.classify, load_label, remove_label, cats_heading = _MODE[mode]
        self.Title = self.title
        self.load_button.Content = load_label
        self.remove_button.Content = remove_label
        self.cats_head.Text = cats_heading
        self.in_head.Text = {FAMILY: "In family", ADD_TO_FAMS: ""}.get(mode, "In project")
        self.rows = []
        self.cat_checks = []
        self.fam_checks = []

        if mode == PROJECT:
            cats = binder.bindable_categories(doc)
            self._build_category_checklist(sorted((c.Name for c in cats.values()), key=lambda n: n.lower()))
            self.panel_rule.Text = ("For parameters already in the project, Param adds categories and can change "
                                    "the properties group. It never removes categories or switches Instance/Type.")
        elif mode == FAMILY:
            self.cat_box.Visibility = Visibility.Collapsed
            self.panel_rule.Text = ("For parameters already in this family, Param can change the properties "
                                    "group. It never switches Instance/Type.")
        else:
            self.cat_box.Visibility = Visibility.Collapsed
            self.panel_rule.Text = ("Param never changes a parameter a family already has (not even its group). "
                                    "A family with a different parameter of the same name is skipped.")
        if mode == ADD_TO_FAMS:
            self.fam_box.Visibility = Visibility.Visible
            self.not_loaded_only.Visibility = Visibility.Collapsed
            self._build_family_checklist(families.editable_families(doc))

        for label in binder.group_labels():
            self.group_combo.Items.Add(label)

        self.sp_path = spfile.current_path(app)
        if not self.sp_path:
            self.sp_path = forms.pick_file(
                file_ext="txt", title="No shared parameter file is set in Revit. Choose one") or ""
        if self.sp_path:
            self.reload()
        else:
            self.summary_text.Text = "Choose a shared parameter file with Browse."
        self._load_panel()
        winsize.remember(self, "param", [self.param_list, self.cat_panel.Parent, self.fam_panel.Parent])

    # --- loading the file and the project/family ----------------------------

    def _scan(self):
        if self.mode == FAMILY:
            return project.scan_family(self.doc)
        if self.mode == ADD_TO_FAMS:
            return project.ProjectState({}, {})
        return project.scan(self.doc)

    def reload(self):
        self.sp_box.Text = self.sp_path
        sp_params = spfile.read_params(self.app, self.sp_path)
        state = self._scan()

        self.rows = []
        for p in sp_params:
            bound = state.bound.get(p.guid)
            self.rows.append(Row(p, _choice_of(bound), bound, state.clash_for(p.name, p.guid),
                                 self.classify, self.mode))

        in_file = set(p.guid for p in sp_params)
        heading = "In {}, but not in this shared parameter file".format(
            "this family" if self.mode == FAMILY else "this project")
        for b in [b for g, b in state.bound.items() if g not in in_file] + state.plain:
            sp = spfile.SpParam(b.name if b.guid else u"{}  (not shared)".format(b.name), b.guid, heading,
                                "Not in the shared parameter file", "")
            row = Row(sp, _choice_of(b), b, False, lambda *a: status.NOT_IN_FILE, self.mode)
            row.extra = True
            self.rows.append(row)
        self._render()

    def _render(self):
        self.param_list.Items.Clear()
        self.cols.forget_rows()
        group = None
        for row in sorted(self.rows, key=lambda r: (r.extra, r.sp.group.lower(), r.sp.name.lower())):
            if row.sp.group != group:
                group = row.sp.group
                self.param_list.Items.Add(_heading_item(group, group))
            row.item = self._make_row(row)
            self.param_list.Items.Add(row.item)
            row.refresh()
        self.refilter()

    def _make_row(self, row):
        grid = self.cols.add(Grid())

        row.check = CheckBox()
        row.check.VerticalAlignment = VerticalAlignment.Center
        row.check.Click += lambda s, e, r=row: self._tick_clicked(r)

        name = _text(row.sp.name, trim=True)
        name.ToolTip = u"{}\n\n{}  |  {}".format(row.sp.description or "(no description)",
                                                  row.sp.datatype, row.sp.guid)
        row.in_label = _text("", "Success")
        row.in_label.FontWeight = FontWeights.SemiBold
        row.status_label = _text("")
        row.cats_label = _text("", trim=True)
        row.kind_label = _text("")
        row.group_label = _text("", "Muted", trim=True)

        for i, ctl in enumerate((row.check, name, row.in_label, row.status_label, row.cats_label,
                                 row.kind_label, row.group_label)):
            if i == 4:
                ctl.Margin = Thickness(0, 0, 8, 0)
            Grid.SetColumn(ctl, i)
            grid.Children.Add(ctl)

        item = ListBoxItem()
        item.Content = grid
        item.Tag = row
        item.Padding = Thickness(2, 2, 2, 2)
        return item

    # --- selection and ticking -----------------------------------------------

    def _selected_rows(self):
        """Selected rows that are currently shown (Shift-select can reach hidden ones)."""
        out = []
        for item in self.param_list.SelectedItems:
            if isinstance(item.Tag, Row) and item.Visibility == Visibility.Visible:
                out.append(item.Tag)
        return out

    def _tick_clicked(self, row):
        selected = self._selected_rows()
        if row in selected and len(selected) > 1:
            for r in selected:
                if r.check.IsEnabled:
                    r.check.IsChecked = row.check.IsChecked
        self._update_count()

    def tick_selected(self, sender, args):
        for r in self._selected_rows():
            if r.check.IsEnabled:
                r.check.IsChecked = True
        self._update_count()

    def tick_none(self, sender, args):
        for r in self.rows:
            r.check.IsChecked = False
        self._update_count()

    def list_key(self, sender, args):
        """Space ticks the selected rows; if they're all ticked already, it unticks them."""
        if args.Key != Key.Space:
            return
        rows = [r for r in self._selected_rows() if r.check.IsEnabled]
        value = any(not r.check.IsChecked for r in rows)  # like Gmail: any unticked -> tick all
        for r in rows:
            r.check.IsChecked = value
        args.Handled = True
        self._update_count()

    def selection_changed(self, sender, args):
        self._load_panel()
        self._update_count()

    def _update_count(self, *args):
        ticked = [r for r in self.rows if r.ticked]
        text = "{} ticked  |  {} selected".format(len(ticked), len(self._selected_rows()))
        can_load = any(r.can_load for r in ticked)
        can_remove = any(r.can_remove for r in ticked)
        if self.mode == ADD_TO_FAMS:
            nfam = sum(1 for cb in self.fam_checks if cb.IsChecked)
            text += "  |  {} famil{} ticked".format(nfam, "y" if nfam == 1 else "ies")
            can_load = can_load and nfam > 0
            can_remove = can_remove and nfam > 0
        self.count_text.Text = text
        self.load_button.IsEnabled = can_load
        self.remove_button.IsEnabled = can_remove

    # --- filtering ------------------------------------------------------------

    def refilter(self, *args):
        self.search_hint.Visibility = Visibility.Collapsed if self.search_box.Text else Visibility.Visible
        text = (self.search_box.Text or "").strip().lower()
        only_new = bool(self.not_loaded_only.IsChecked) and self.mode != ADD_TO_FAMS
        shown_groups = set()
        for row in self.rows:
            visible = not text or text in row.sp.name.lower()
            if only_new and row.status not in status.NOT_IN_PROJECT:
                visible = False
            row.item.Visibility = Visibility.Visible if visible else Visibility.Collapsed
            if visible:
                shown_groups.add(row.sp.group)
        for item in self.param_list.Items:
            if not isinstance(item.Tag, Row) and item.Tag is not None:
                item.Visibility = Visibility.Visible if item.Tag in shown_groups else Visibility.Collapsed
        self._update_summary()
        self._update_count()

    def _update_summary(self):
        counts = {}
        for row in self.rows:
            counts[row.status] = counts.get(row.status, 0) + 1
        extra = counts.get(status.NOT_IN_FILE, 0)
        n = len(self.rows) - extra
        if self.mode == PROJECT:
            self.summary_text.Text = (
                "{} parameters in the file: {} loaded, {} not loaded, {} with categories to add, "
                "{} with a group to change, {} name clashes.").format(
                n, counts.get(status.LOADED, 0),
                counts.get(status.NOT_LOADED, 0) + counts.get(status.NEEDS_CATS, 0),
                counts.get(status.MISSING_CATS, 0), counts.get(status.GROUP_DIFFERS, 0),
                counts.get(status.CLASH, 0))
            if extra:
                self.summary_text.Text += " {} parameter{} in the project {} not in this file.".format(
                    extra, "" if extra == 1 else "s", "is" if extra == 1 else "are")
        elif self.mode == FAMILY:
            self.summary_text.Text = "{} parameters in the file: {} in this family ({}), {} not, {} name clashes.".format(
                n, counts.get(status.LOADED, 0) + counts.get(status.WRONG_KIND, 0)
                + counts.get(status.GROUP_DIFFERS, 0), self.doc.Title,
                counts.get(status.NOT_LOADED, 0), counts.get(status.CLASH, 0))
        else:
            self.summary_text.Text = ("{} parameters in the file. Tick parameters on the left and families on the "
                                      "right. Each family is opened in the background, changed and reloaded; "
                                      "values already set in the project are kept.").format(n)

    # --- categories checklist (project mode) -----------------------------------

    def _build_category_checklist(self, names):
        for name in names:
            cb = CheckBox()
            cb.Content = _text(name)  # a TextBlock, so underscores aren't eaten as shortcuts
            cb.Tag = name
            cb.Margin = Thickness(0, 2, 0, 2)
            self.cat_panel.Children.Add(cb)
            self.cat_checks.append(cb)

    def filter_categories(self, sender, args):
        self.cat_hint.Visibility = Visibility.Collapsed if self.cat_search.Text else Visibility.Visible
        text = (self.cat_search.Text or "").strip().lower()
        for cb in self.cat_checks:
            show = not text or text in cb.Tag.lower() or cb.IsChecked
            cb.Visibility = Visibility.Visible if show else Visibility.Collapsed

    def clear_categories(self, sender, args):
        for cb in self.cat_checks:
            cb.IsChecked = False
        self.filter_categories(None, None)

    # --- families checklist (Add to Families mode) --------------------------------

    def _build_family_checklist(self, infos):
        category = None
        self._fam_headings = []
        for info in infos:
            if info.category != category:
                category = info.category
                head = _text(category, "Text")
                head.FontWeight = FontWeights.SemiBold
                head.Margin = Thickness(0, 6, 0, 2)
                head.Tag = category
                self.fam_panel.Children.Add(head)
                self._fam_headings.append(head)
            cb = CheckBox()
            cb.Content = _text(info.name)
            cb.Tag = info
            cb.Margin = Thickness(8, 2, 0, 2)
            cb.Click += self._update_count
            self.fam_panel.Children.Add(cb)
            self.fam_checks.append(cb)
        if not infos:
            self.fam_panel.Children.Add(_text("No editable families in this project.", "Muted"))

    def filter_families(self, sender, args):
        self.fam_hint.Visibility = Visibility.Collapsed if self.fam_search.Text else Visibility.Visible
        text = (self.fam_search.Text or "").strip().lower()
        shown = set()
        for cb in self.fam_checks:
            info = cb.Tag
            show = not text or text in info.name.lower() or text in info.category.lower() or cb.IsChecked
            cb.Visibility = Visibility.Visible if show else Visibility.Collapsed
            if show:
                shown.add(info.category)
        for head in self._fam_headings:
            head.Visibility = Visibility.Visible if head.Tag in shown else Visibility.Collapsed

    def clear_families(self, sender, args):
        for cb in self.fam_checks:
            cb.IsChecked = False
        self.filter_families(None, None)
        self._update_count()

    def tick_selected_families(self, sender, args):
        ids = list(self.uidoc.Selection.GetElementIds()) if self.uidoc is not None else []
        wanted = families.families_of_selection(self.doc, ids)
        n = 0
        for cb in self.fam_checks:
            if cb.Tag.id in wanted:
                cb.IsChecked = True
                n += 1
        self.filter_families(None, None)
        self._update_count()
        if not n:
            forms.alert("No families found in your selection. Select doors, furniture and so on in Revit "
                        "(or families in the Project Browser) before opening Param.", title="Param")

    # --- the settings panel --------------------------------------------------------

    def _load_panel(self):
        """Show the selected rows' settings. With several rows, show only what they share."""
        rows = [r for r in self._selected_rows() if not r.extra]
        self.settings_box.IsEnabled = bool(rows)
        self.cat_box.IsEnabled = bool(rows)
        self.panel_note.Text = ""
        if not rows:
            self.sel_title.Text = ("Parameters not in this file can only be removed" if self._selected_rows()
                                   else "Select parameters in the list")
            for cb in self.cat_checks:
                cb.IsChecked = False
            self.kind_instance.IsChecked = False
            self.kind_type.IsChecked = False
            self.group_combo.SelectedIndex = -1
            return

        self.sel_title.Text = rows[0].sp.name if len(rows) == 1 else "{} parameters selected".format(len(rows))
        common = set(c.lower() for c in rows[0].choice.categories)
        for r in rows[1:]:
            common &= set(c.lower() for c in r.choice.categories)
        for cb in self.cat_checks:
            cb.IsChecked = cb.Tag.lower() in common

        kinds = set(r.choice.kind for r in rows)
        self.kind_instance.IsChecked = kinds == set([status.INSTANCE])
        self.kind_type.IsChecked = kinds == set([status.TYPE])
        groups = set(r.choice.group for r in rows)
        self.group_combo.SelectedItem = groups.pop() if len(groups) == 1 else None
        if len(rows) > 1:
            self.panel_note.Text = "Only the settings all selected parameters share are shown. Apply sets them on all of them."
        self.filter_categories(None, None)

    def apply(self, sender, args):
        rows = [r for r in self._selected_rows() if not r.extra]
        if not rows:
            return
        picked = [cb.Tag for cb in self.cat_checks if cb.IsChecked]
        kind = status.INSTANCE if self.kind_instance.IsChecked else \
            status.TYPE if self.kind_type.IsChecked else None
        group = self.group_combo.SelectedItem

        if self.mode == PROJECT:
            # Rooms, Sheets etc. have no types: refuse before anything changes.
            bad = status.no_type_categories(picked)
            if bad and any((kind or r.choice.kind) == status.TYPE for r in rows):
                forms.alert("{} can't hold Type parameters (they have no types).\n\n"
                            "Choose Instance, or untick {}.".format(", ".join(bad), ", ".join(bad)),
                            title="Param")
                return

        kept = 0
        for r in rows:
            cats = list(picked) if self.mode == PROJECT else []
            if self.mode == PROJECT and r.bound is not None:  # never remove categories already there
                lower = set(p.lower() for p in cats)
                extra = [c for c in r.bound.categories if c.lower() not in lower]
                kept += 1 if extra else 0
                cats += extra
            r.choice = status.Choice(cats, kind or r.choice.kind, group or r.choice.group)
            r.refresh()
        self._update_summary()
        self._update_count()
        if kept:
            self.panel_note.Text = ("{} parameter(s) already in the project keep their existing categories; "
                                    "Param doesn't remove categories.").format(kept)

    # --- buttons ---------------------------------------------------------------------

    def browse_sp(self, sender, args):
        path = forms.pick_file(file_ext="txt", title="Choose a shared parameter file")
        if path:
            self.sp_path = path
            self.reload()
            self._load_panel()

    def close(self, sender, args):
        self.Close()

    def load(self, sender, args):
        ticked = [r for r in self.rows if r.ticked and r.can_load]
        if not ticked:
            return
        actions = {PROJECT: self._load_project, FAMILY: self._load_family, ADD_TO_FAMS: self._load_families}
        self._guarded(actions[self.mode], ticked)

    def remove(self, sender, args):
        ticked = [r for r in self.rows if r.ticked and r.can_remove]
        if not ticked:
            return
        actions = {PROJECT: self._remove_project, FAMILY: self._remove_family, ADD_TO_FAMS: self._remove_families}
        self._guarded(actions[self.mode], ticked)

    def _guarded(self, action, ticked):
        try:
            action(ticked)
        except ParamError as ex:
            problem.show(self._tool_name(), str(ex), _ICONS, doc=self.doc, trace=traceback.format_exc())
        except Cancelled:
            forms.alert("Cancelled. Nothing was changed.", title="Param")
        except Exception as ex:
            problem.show(self._tool_name(), u"Nothing was changed. Revit said:\n{}".format(ex), _ICONS,
                         doc=self.doc, trace=traceback.format_exc())

    def _tool_name(self):
        return "Add to Families" if self.mode == ADD_TO_FAMS else "Shared Parameters"

    _LOSS = ("Their values are deleted, and schedule fields, tags, filters and formulas that use them "
             "lose them.\n\nThis is one step you can undo with Ctrl+Z.")

    def _remove_project(self, ticked):
        lines = []
        total = 0
        for r in ticked:
            n = binder.count_values(self.doc, self._job(r), r.bound.categories)
            total += n
            lines.append(u"• {}: {}".format(r.sp.name, "{} value{}".format(n, "" if n == 1 else "s") if n else "no values"))
        if not forms.alert(
                "Remove {} project parameter(s) from {}?\n\n{}\n\n{} value(s) in total will be lost. {}\n\n"
                "Families that contain these parameters keep their own copy.".format(
                    len(ticked), self.doc.Title, "\n".join(lines[:25]), total, self._LOSS),
                title="Remove parameters", yes=True, no=True):
            return
        outcomes = binder.remove(self.doc, [self._job(r) for r in ticked])
        removed = sum(1 for o in outcomes if o.result == binder.REMOVED)
        msg = ["{} removed, {} not.".format(removed, len(outcomes) - removed)]
        msg += [u"• {}: {}".format(o.job.name, o.message) for o in outcomes if o.result != binder.REMOVED]
        forms.alert("\n".join(msg[:40]), title="Param")
        self.reload()
        self._load_panel()

    def _job(self, r):
        return binder.Job(r.sp.guid, r.sp.name, [], True, "", r.bound.def_id)

    def _remove_family(self, ticked):
        if not forms.alert("Remove {} parameter(s) from {}?\n\n{}\n\n{}".format(
                len(ticked), self.doc.Title, "\n".join(r.sp.name for r in ticked[:25]), self._LOSS),
                title="Remove parameters", yes=True, no=True):
            return
        results = families.remove_in_family_editor(self.doc, self._fam_jobs(ticked))
        self._report_families(results, one_family=True)
        self.reload()
        self._load_panel()

    def _remove_families(self, ticked):
        infos = [cb.Tag for cb in self.fam_checks if cb.IsChecked]
        if not forms.alert(
                "Remove {} parameter(s) from {} famil{}, wherever they're found?\n\n{}\n\n"
                "Each family is opened in the background, changed and reloaded into {}. "
                "Library files are not changed.\n\n{}".format(
                    len(ticked), len(infos), "y" if len(infos) == 1 else "ies",
                    "\n".join(r.sp.name for r in ticked[:25]), self.doc.Title, self._LOSS),
                title="Remove parameters", yes=True, no=True):
            return
        jobs = self._fam_jobs(ticked)
        with forms.ProgressBar(title="Removing parameters from families", cancellable=True) as bar:
            results = families.remove_from_families(self.doc, infos, jobs, self._progress(bar))
        self._report_families(results, one_family=False)

    def _progress(self, bar):
        def progress(step, total, name):
            if bar.cancelled:
                raise Cancelled()
            bar.title = "{} ({}/{})".format(name, step, total)
            bar.update_progress(step - 1, total)
        return progress

    def _fam_jobs(self, ticked):
        return [families.FamJob(r.sp.guid, r.sp.name, r.choice.kind == status.INSTANCE, r.choice.group)
                for r in ticked]

    def _load_project(self, ticked):
        no_cats = [r.sp.name for r in ticked if not r.choice.categories]
        if no_cats:
            forms.alert("Pick categories for these first (select them, tick categories on the right, "
                        "then Apply to selected):\n\n" + "\n".join(no_cats[:25]), title="Param")
            return
        if not forms.alert("Load {} parameter(s) into {}?\n\nThis is one step you can undo with Ctrl+Z.".format(
                len(ticked), self.doc.Title), title="Param", yes=True, no=True):
            return
        jobs = [binder.Job(r.sp.guid, r.sp.name, r.choice.categories,
                           r.choice.kind == status.INSTANCE, r.choice.group) for r in ticked]
        outcomes = binder.apply(self.doc, self.app, self.sp_path, jobs)
        done = [o for o in outcomes if o.ok]
        lines = ["{} loaded or updated, {} failed.".format(len(done), len(outcomes) - len(done))]
        for o in outcomes:
            if o.result in (binder.EXTENDED, binder.FAILED) or o.message:
                lines.append(u"• {}: {}{}".format(o.job.name, o.result,
                                                      " - " + o.message if o.message else ""))
        forms.alert("\n".join(lines[:40]), title="Param")
        self.reload()
        self._load_panel()

    def _load_family(self, ticked):
        results = families.add_in_family_editor(self.doc, self.app, self.sp_path, self._fam_jobs(ticked))
        self._report_families(results, one_family=True)
        self.reload()
        self._load_panel()

    def _load_families(self, ticked):
        infos = [cb.Tag for cb in self.fam_checks if cb.IsChecked]
        if not forms.alert(
                "Add {} parameter(s) to {} famil{}?\n\nEach family is opened in the background, changed and "
                "reloaded into {}. Values already set in the project are kept. Library files are not changed.\n\n"
                "This is one step you can undo with Ctrl+Z.".format(
                    len(ticked), len(infos), "y" if len(infos) == 1 else "ies", self.doc.Title),
                title="Param", yes=True, no=True):
            return
        jobs = self._fam_jobs(ticked)
        with forms.ProgressBar(title="Adding parameters to families", cancellable=True) as bar:
            results = families.add_to_families(self.doc, self.app, self.sp_path, infos, jobs, self._progress(bar))
        self._report_families(results, one_family=False)

    def _report_families(self, results, one_family):
        by_family = {}
        for r in results:
            by_family.setdefault(r.family_name, []).append(r)
        removing = any(r.result in (families.REMOVED, families.NOT_THERE) for r in results)
        done_kind = families.REMOVED if removing else families.ADDED
        done = sum(1 for r in results if r.result == done_kind)
        failed = sum(1 for r in results if r.result == families.FAILED)
        summary = "{} parameter(s) {} across {} famil{}. {} problem(s).".format(
            done, done_kind, len(by_family), "y" if len(by_family) == 1 else "ies",
            sum(1 for r in results if r.result in (families.CLASH, families.FAILED)))
        moved = sum(1 for r in results if r.result == families.MOVED)
        if moved:
            summary += " {} moved to another properties group.".format(moved)

        if one_family:
            lines = [summary] + [u"• {}: {}{}".format(r.job.name, r.result, " - " + r.message if r.message else "")
                                 for r in results if r.result != done_kind]
            forms.alert("\n".join(lines[:40]), title="Param")
            return

        out = script.get_output()
        out.print_md("## {} families".format("Remove from" if removing else "Add to"))
        out.print_md(summary)
        for name in sorted(by_family, key=lambda n: n.lower()):
            rs = by_family[name]
            parts = []
            for kind in (families.ADDED, families.REMOVED, families.ALREADY, families.NOT_THERE,
                         families.CLASH, families.FAILED):
                names = [r.job.name for r in rs if r.result == kind]
                if names:
                    parts.append("**{}**: {}".format(kind, ", ".join(names)))
            out.print_md("- **{}**: {}".format(name, "; ".join(parts)))
            for r in rs:
                if r.result == families.FAILED and r.message:
                    out.print_md("    - {}: {}".format(r.job.name, r.message))
        forms.alert(summary + ("\n\nThe full list is in the pyRevit output window." if failed or len(by_family) > 1 else ""),
                    title="Param")


def _choice_of(bound):
    """What the user starts with: the project's own settings if it's there already."""
    if bound is None:
        return status.Choice()
    return status.Choice(bound.categories, status.INSTANCE if bound.is_instance else status.TYPE, bound.group)


def show(doc, app, mode, uidoc=None):
    ParamWindow(doc, app, mode, uidoc).ShowDialog()
