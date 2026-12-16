# -*- coding: utf-8 -*-
"""All user interface: picking the source, the main dialog and the result summary."""
import json
import os

from pyrevit import forms, script
from System import TimeSpan
from System.Windows import Duration, Point, SystemParameters, Thickness, UIElement, Visibility
from System.Windows.Controls import CheckBox, TextBlock
from System.Windows.Media import ScaleTransform, TranslateTransform
from System.Windows.Media.Animation import DoubleAnimation, EasingMode, ExponentialEase

import bonneytools
from bonneytools import __version__, compat, theme, winsize
from transmittal import TransmittalError, categories, cloud, marks, naming, sources
from transmittal.exporter import LINKS_BUNDLE, LINKS_REMOVE, TransmittalJob
from transmittal.log import _duration

_HERE = os.path.dirname(__file__)
XAML = os.path.join(_HERE, "TransmittalDialog.xaml")
SOURCE_XAML = os.path.join(_HERE, "SourcePicker.xaml")
RESULT_XAML = os.path.join(_HERE, "ResultDialog.xaml")
_ICONS = os.path.join(bonneytools.EXT_ROOT, "BAD Tools.tab", "Handover.panel", "Transmittal.pushbutton")


def _visible(flag):
    return Visibility.Visible if flag else Visibility.Collapsed


def _reveal(element, ms, grow=None, rise=None):
    """Fade an element in, growing from `grow` (e.g. 0.9) or rising `rise` pixels.
    Does nothing when Windows animations are turned off (Settings > Accessibility > Visual effects)."""
    if not SystemParameters.ClientAreaAnimation:
        return
    ease = ExponentialEase()
    ease.EasingMode = EasingMode.EaseOut
    ease.Exponent = 6  # starts fast, settles gently; same curve as the button press in Theme.xaml
    span = Duration(TimeSpan.FromMilliseconds(ms))

    def run(target, prop, start, end):
        anim = DoubleAnimation(start, end, span)
        anim.EasingFunction = ease
        target.BeginAnimation(prop, anim)

    if grow:
        scale = ScaleTransform()
        element.RenderTransformOrigin = Point(0, 0.5)  # grow from the left edge, where the eye starts reading
        element.RenderTransform = scale
        run(scale, ScaleTransform.ScaleXProperty, grow, 1.0)
        run(scale, ScaleTransform.ScaleYProperty, grow, 1.0)
    if rise:
        shift = TranslateTransform()
        element.RenderTransform = shift
        run(shift, TranslateTransform.YProperty, rise, 0.0)
    run(element, UIElement.OpacityProperty, 0.0, 1.0)


_LIVE, _FILE, _CLOUD = "live", "file", "cloud"


# --- Source selection (the start page) ---------------------------------------

class SourcePicker(forms.WPFWindow):
    """Start page: three cards for the open model, a model on a drive, or a cloud model."""

    def __init__(self, doc):
        forms.WPFWindow.__init__(self, theme.load(SOURCE_XAML, _ICONS), literal_string=True)
        self.choice = None
        self.version_text.Text = "BAD Tools {}".format(__version__)
        if doc is None:
            self.live_card.IsEnabled = False
            self.live_text.Text = "No model is open right now."
        elif doc.IsFamilyDocument:
            self.live_card.IsEnabled = False
            self.live_text.Text = "Family files can't be sent as a transmittal."
        elif doc.IsWorkshared:
            self.live_text.Text = "{}. Includes changes you haven't synced yet.".format(doc.Title)
        else:
            self.live_text.Text = "{}. Uses your last save.".format(doc.Title)

    def _pick(self, choice):
        self.choice = choice
        self.Close()

    def pick_live(self, sender, args):
        self._pick(_LIVE)

    def pick_file(self, sender, args):
        self._pick(_FILE)

    def pick_cloud(self, sender, args):
        self._pick(_CLOUD)

    def cancel(self, sender, args):
        self.Close()


OPEN_CENTRAL = (
    "This is the central file itself, opened directly. Revit can't make a copy of a central "
    "while it's open, so Transmittal can't use it.\n\n"
    "Close it, then do one of these:\n"
    u"\u2022 Open a local copy (File \u25b8 Open, tick \"Create New Local\") and choose \"The open model\".\n"
    u"\u2022 Or, from the Home screen, choose \"A model on a drive\" and pick the central file."
)


def choose_source(doc):
    """Show the start page and return a SourceModel, or None if the user cancels at any point."""
    picker = SourcePicker(doc)
    picker.ShowDialog()
    if picker.choice == _LIVE:
        if compat.is_central_itself(doc):
            raise TransmittalError(OPEN_CENTRAL)
        save_first = False
        if doc.IsModified:
            save_first = ask_save_local(doc)
            if save_first is None:
                return None
        return sources.from_live(doc, save_first)
    if picker.choice == _FILE:
        path = forms.pick_file(file_ext="rvt", title="Choose the model to send")
        return _reading(sources.from_file, path) if path else None
    if picker.choice == _CLOUD:
        return _choose_cloud_source()
    return None


def _choose_cloud_source():
    models = cloud.list_cached_models()
    if not models:
        forms.alert(
            "No cloud models found on this PC.\n\nOpen the model once in Revit to make it appear here.",
            title="Transmittal",
        )
        return None
    picked = forms.SelectFromList.show(
        models, name_attr="display_name", title="Choose a cloud model",
        button_name="Select", multiselect=False,
    )
    return _reading(sources.from_cloud, picked) if picked else None


def _reading(make_source, arg):
    """Closed models are opened briefly in the background to read their sheets: show that it's working."""
    with forms.ProgressBar(title=u"Reading sheets\u2026", indeterminate=True):
        return make_source(arg)


def ask_save_local(doc):
    """True = save first, False = continue without saving, None = cancel."""
    if doc.IsWorkshared:
        what = "Save your local copy first? This does NOT sync to central."
    elif doc.IsModelInCloud:
        what = "Save the model first? This saves it to the cloud."
    else:
        what = "Save the model first?"
    save, skip = "Save, then continue", "Continue without saving"
    answer = forms.alert(
        "The model has unsaved changes.\n\n{}\n\nIf you don't save, the transmittal includes everything up to your last save.".format(what),
        title="Transmittal", options=[save, skip, "Cancel"],
    )
    if answer == save:
        return True
    if answer == skip:
        return False
    return None


# --- Main dialog ------------------------------------------------------------

class TransmittalDialog(forms.WPFWindow):
    def __init__(self, source):
        self._checks = []  # before loading: XAML events can fire while it loads
        self._sheet_checks = []
        self._categories = []  # labels of the categories to remove
        forms.WPFWindow.__init__(self, theme.load(XAML, _ICONS), literal_string=True)
        self.source = source
        self.job = None
        self._config = script.get_config()
        self._auto_name = None
        self._missing = []
        self._splash = None  # SheetInfo

        self.source_label.Text = source.label
        self.source_label.ToolTip = source.label
        if source.live_doc is not None:
            self.mode_label.Text = "Live model"
        else:
            self.mode_label.Text = "Cloud model" if source.is_cloud else "Closed model"
        self.source_detail.Text = ("Workshared, {} worksets".format(len(source.worksets))
                                   if source.is_workshared else "Not workshared")
        self.output_box.Text = self._config.get_option("last_output", "")
        self._init_worksets()
        self._init_sheets()
        if source.warnings:
            self.warnings_text.Text = "\n".join(source.warnings)
            self.warnings_box.Visibility = Visibility.Visible
        self.update_summary()
        winsize.remember(self, "transmittal")

    def _update_name(self):
        """Rebuild the name from Project Information and the splash sheet's revision.
        A name the user has edited is left alone."""
        revision = self._splash.revision if self._splash else ""
        name, self._missing, filled, from_param = naming.build(self.source.name_inputs, revision)
        if self._auto_name is None or self.name_box.Text == self._auto_name:
            self.name_box.Text = name
        self._auto_name = name
        notes = []
        if not from_param:
            notes.append("Project File Name is empty, so the name was built from Project Information.")
        if self._missing:
            notes.append("Missing: {}. Fill them in, or type the full name here.".format(", ".join(self._missing)))
        elif filled:
            notes.append("Not set, so shown as XX: {}.".format(", ".join(filled)))
        if notes:
            self._hint(" ".join(notes), "WarnText")
        else:
            self._hint(u"\u2713  Project File Name + revision {} of the splash sheet. You can edit it.".format(revision),
                       "Success")

    def _hint(self, text, colour):
        self.name_hint.Text = text
        self.name_hint.Foreground = theme.brush(self, colour)

    def _init_worksets(self):
        if not self.source.is_workshared:
            self.worksets_group.Visibility = Visibility.Collapsed
            self.not_workshared_note.Visibility = Visibility.Visible
            self.keepws_check.Visibility = Visibility.Collapsed
            return
        for ws in self.source.worksets:
            label = TextBlock()
            label.Text = ws.name  # a TextBlock, so underscores in names aren't eaten as keyboard shortcuts
            cb = CheckBox()
            cb.Content = label
            cb.IsChecked = True
            cb.Tag = ws
            cb.Margin = Thickness(0, 2, 0, 2)
            cb.Click += self._update_count
            self.worksets_panel.Children.Add(cb)
            self._checks.append(cb)
        self._update_count()

    def _remembered(self):
        try:
            return json.loads(self._config.get_option("splash_sheets", "{}"))
        except ValueError:
            return {}

    def _init_sheets(self):
        sheets = self.source.sheets
        for s in sheets:
            self.splash_combo.Items.Add(s.label)
        if not sheets:
            for el in (self.splash_combo, self.sheets_splash, self.sheets_choose):
                el.IsEnabled = False
            self.sheets_keep.IsChecked = True
            self.splash_hint.Text = "This model has no sheets."
            self._update_name()
            return
        numbers = [s.number for s in sheets]
        remembered = self._remembered().get(self.source.label)
        # Setting SelectedIndex fires splash_changed, which sets the splash sheet and the name.
        self.splash_combo.SelectedIndex = numbers.index(remembered) if remembered in numbers else 0
        self._views_follow_splash()

    def _views_follow_splash(self):
        """Keeping only the splash sheet means keeping only its views too: tick Delete views not on sheets.
        The user can still untick it; picking another sheet option leaves it as it is."""
        if self.sheets_splash.IsChecked:
            self.views_check.IsChecked = True
            self.toggle_views(None, None)

    def splash_changed(self, sender, args):
        if not hasattr(self, "source") or self.splash_combo.SelectedIndex < 0:
            return
        self._splash = self.source.sheets[self.splash_combo.SelectedIndex]
        self.splash_hint.Text = ("Current revision {}. Used in the file name.".format(self._splash.revision)
                                 if self._splash.revision else "This sheet has no revision yet, so the name uses XX.")
        for cb in self._sheet_checks:
            self._style_sheet_check(cb)
        self._update_name()
        self._update_sheet_count()

    def _style_sheet_check(self, cb):
        is_splash = cb.Tag is self._splash
        cb.Content.Text = cb.Tag.label + ("  (splash)" if is_splash else "")
        cb.IsEnabled = not is_splash
        if is_splash:
            cb.IsChecked = False

    def sheets_mode(self, sender, args):
        choose = bool(self.sheets_choose.IsChecked)
        if choose and not self._sheet_checks:
            for s in self.source.sheets:
                cb = CheckBox()
                cb.Content = TextBlock()  # a TextBlock, so underscores in names aren't eaten as shortcuts
                cb.Tag = s
                cb.IsChecked = True
                cb.Margin = Thickness(0, 2, 0, 2)
                cb.Click += self._update_sheet_count
                self._style_sheet_check(cb)
                self.sheets_panel.Children.Add(cb)
                self._sheet_checks.append(cb)
        self._views_follow_splash()
        self.sheets_panel_group.Visibility = _visible(choose)
        if choose:
            _reveal(self.sheets_panel_group, 150, rise=6)
        self._update_sheet_count()

    def _set_sheet_checks(self, value):
        for cb in self._sheet_checks:
            if cb.IsEnabled:
                cb.IsChecked = value
        self._update_sheet_count()

    def sheets_all_on(self, sender, args):
        self._set_sheet_checks(True)

    def sheets_all_off(self, sender, args):
        self._set_sheet_checks(False)

    def _update_sheet_count(self, *args):
        self.sheets_count.Text = "{} of {} removed".format(len(self._sheets_to_remove()),
                                                           max(len(self.source.sheets) - 1, 0))
        self.update_summary()

    def _sheets_to_remove(self):
        """Sheet numbers to delete from the transmittal. Never the splash sheet."""
        if not self._splash or self.sheets_keep.IsChecked:
            return []
        if self.sheets_splash.IsChecked:
            return [s.number for s in self.source.sheets if s is not self._splash]
        return [cb.Tag.number for cb in self._sheet_checks if cb.IsChecked and cb.Tag is not self._splash]

    def _update_count(self, *args):
        kept = sum(1 for cb in self._checks if cb.IsChecked)
        self.worksets_count.Text = "{} of {}".format(kept, len(self._checks))
        self.update_summary()

    def update_summary(self, *args):
        """The footer line that says what Create transmittal will do. Updates as options change."""
        if not hasattr(self, "source"):
            return
        parts = []
        if self.source.is_workshared:
            kept = sum(1 for cb in self._checks if cb.IsChecked)
            parts.append("{} workset{} {}".format(kept, "" if kept == 1 else "s",
                                                  "kept as worksets" if self.keepws_check.IsChecked
                                                  else "merged into one model"))
        else:
            parts.append("Clean copy")
        wanted = marks.parse(self.marks_box.Text)
        if wanted:
            parts.append("elements marked {} removed".format(" or ".join(wanted)))
        if self._categories:
            n = len(self._categories)
            parts.append("{} categor{} removed".format(n, "y" if n == 1 else "ies"))
        removing = self._sheets_to_remove()
        if removing and self.sheets_splash.IsChecked:
            parts.append("every sheet but {} removed".format(self._splash.number))
        elif removing:
            parts.append("{} sheet{} removed".format(len(removing), "" if len(removing) == 1 else "s"))
        parts.append("linked models copied" if self.links_bundle.IsChecked else "links and imports removed")
        if self.views_check.IsChecked:
            parts.append("views not on sheets deleted" + (" (3D kept)" if self.keep3d_check.IsChecked else ""))
        if self.purge_check.IsChecked:
            parts.append("purged")
        self.summary_text.Text = ", ".join(parts)

    # XAML event handlers ----------------------------------------------------

    def browse_output(self, sender, args):
        folder = forms.pick_folder(title="Where should the transmittal go?")
        if folder:
            self.output_box.Text = folder

    def select_all(self, sender, args):
        self._set_visible_checks(True)

    def select_none(self, sender, args):
        self._set_visible_checks(False)

    def _set_visible_checks(self, value):
        for cb in self._checks:
            if cb.Visibility == Visibility.Visible:
                cb.IsChecked = value
        self._update_count()

    def filter_worksets(self, sender, args):
        self.filter_hint.Visibility = _visible(not self.filter_box.Text)
        text = self.filter_box.Text.strip().lower()
        for cb in self._checks:
            cb.Visibility = _visible(not text or text in cb.Tag.name.lower())

    def choose_categories(self, sender, args):
        # return_all, then read the ticks: otherwise pyRevit also returns rows that are only highlighted.
        rows = forms.SelectFromList.show(
            [forms.TemplateListItem(label, checked=label in self._categories) for label, _ in categories.CATEGORIES],
            title="Categories to remove", button_name="Use ticked categories", multiselect=True, return_all=True)
        if rows is None:  # closed without choosing: keep what was ticked before
            return
        self._categories = [r.item for r in rows if r.state]
        self.cats_text.Text = ", ".join(self._categories) or "None chosen"
        self.update_summary()

    def toggle_views(self, sender, args):
        self.keep3d_check.IsEnabled = bool(self.views_check.IsChecked)
        self.update_summary()

    def toggle_more(self, sender, args):
        self.more_panel.Visibility = _visible(self.more_toggle.IsChecked)
        if self.more_toggle.IsChecked:
            _reveal(self.more_panel, 150, rise=6)

    def cancel(self, sender, args):
        self.Close()

    def export(self, sender, args):
        folder = self.output_box.Text.strip()
        if not folder or not os.path.isdir(folder):
            forms.alert("Choose an output folder that exists.", title="Transmittal")
            return
        excluded = [cb.Tag for cb in self._checks if not cb.IsChecked]
        if self.source.is_workshared and len(excluded) == len(self._checks):
            forms.alert("Keep at least one workset.", title="Transmittal")
            return

        if self._missing and self.name_box.Text == self._auto_name:
            forms.alert("The file name is incomplete. Type the full name, or fill in Project Information first.",
                        title="Transmittal")
            return
        file_name = naming.safe_file_name(self.name_box.Text)
        if not file_name:
            forms.alert("Enter a file name.", title="Transmittal")
            return
        if os.path.exists(os.path.join(folder, file_name)):
            if not forms.alert("A transmittal called {} is already in that folder.\n\nReplace it?".format(file_name),
                               title="Transmittal", yes=True, no=True):
                return

        self.job = TransmittalJob(
            output_root=folder,
            file_name=file_name,
            exclude=excluded,
            delete_views=bool(self.views_check.IsChecked),
            keep_3d=bool(self.keep3d_check.IsChecked),
            purge=bool(self.purge_check.IsChecked),
            links_mode=LINKS_BUNDLE if self.links_bundle.IsChecked else LINKS_REMOVE,
            keep_worksets=bool(self.keepws_check.IsChecked),
            audit=bool(self.audit_check.IsChecked),
            remove_sheets=self._sheets_to_remove(),
            splash=self._splash.label if self._splash else "",
            revision=self._splash.revision if self._splash else "",
            marks=marks.parse(self.marks_box.Text),
            categories=list(self._categories),
        )
        self._config.last_output = folder
        if self._splash:
            remembered = self._remembered()
            remembered[self.source.label] = self._splash.number
            self._config.splash_sheets = json.dumps(remembered)
        script.save_config()
        self.Close()


def show(source):
    window = TransmittalDialog(source)
    window.ShowDialog()
    return window.job


# --- Result -----------------------------------------------------------------

class ResultDialog(forms.WPFWindow):
    """The done screen: where the file went, three headline numbers, and buttons to open the record or folder."""

    def __init__(self, result):
        forms.WPFWindow.__init__(self, theme.load(RESULT_XAML, _ICONS), literal_string=True)
        self.result = result
        self.path_box.Text = result.output_path
        self.ws_value.Text = str(len(result.deleted_worksets))
        if result.links:
            self.links_label.Text = "Models copied"
            self.links_value.Text = str(len(result.links))
        else:
            self.links_label.Text = "Links removed"
            self.links_value.Text = str(result.links_removed + result.imports_removed)
        self.time_value.Text = _duration(result.seconds)
        self.record_button.IsEnabled = bool(result.log_path)
        notes = list(result.warnings)
        if result.cascade_losses:
            notes.append("Elements hosted on removed worksets were removed too.")
        if notes:
            shown = notes[:4]  # the record has them all
            more = len(notes) - len(shown)
            self.warn_text.Text = u"\n".join(u"\u2022 " + n for n in shown) + (
                u"\n\u2026and {} more.".format(more) if more else u"") + u"\nThe record lists everything."
            self.warn_box.Visibility = Visibility.Visible
        self.Loaded += lambda sender, args: _reveal(self.done_head, 250, grow=0.9)

    def open_record(self, sender, args):
        os.startfile(self.result.log_path)
        self.Close()

    def open_folder(self, sender, args):
        os.startfile(os.path.dirname(self.result.output_path))
        self.Close()

    def close(self, sender, args):
        self.Close()


def show_result(result):
    ResultDialog(result).ShowDialog()
