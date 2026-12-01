# -*- coding: utf-8 -*-
"""The problem window: what went wrong in plain words, plus "Details for support" to copy and paste.

Used by every button for errors (never for simple notices like "Enter a file name").
details_text() is plain Python (tests/test_problem.py); everything needing Revit or WPF is imported inside.
"""
import datetime
import os
import sys
import traceback

import bonneytools

XAML = os.path.join(os.path.dirname(__file__), "ProblemWindow.xaml")
UNEXPECTED = (u"Something went wrong that BAD Tools didn't expect.\n\n"
              u"Click Copy details and paste them to Claude, so it can be fixed.")


def details_text(tool, message, facts, trace, ext_root=None):
    """The text under "Details for support". facts: [(label, value)]. trace: a traceback string or None."""
    lines = [u"Tool: {}".format(tool)] + [u"{}: {}".format(k, v) for k, v in facts]
    lines += [u"", u"What happened:", message]
    if trace:
        if ext_root:
            # Paths inside the extension are the same on every PC: keep only the part after it.
            trace = trace.replace(ext_root.rstrip(u"\\/") + os.sep, u"").replace(ext_root.rstrip(u"\\/") + u"\\", u"")
        lines += [u"", u"Technical detail (for Claude):", trace.rstrip()]
    return u"\n".join(lines)


def describe_model(doc):
    """e.g. "Block C_jsmith (workshared, local copy)"."""
    if doc is None:
        return u"none open"
    if doc.IsFamilyDocument:
        kind = u"family"
    elif doc.IsModelInCloud:
        kind = u"cloud model"
    elif doc.IsWorkshared:
        from bonneytools import compat
        kind = u"workshared, central file itself" if compat.is_central_itself(doc) else u"workshared, local copy"
    else:
        kind = u"not workshared"
    return u"{} ({})".format(doc.Title, kind)


def _facts(doc, extra):
    from pyrevit import HOST_APP
    try:
        from pyrevit import versionmgr
        pyrevit_version = versionmgr.get_pyrevit_version().get_formatted()
    except Exception:
        pyrevit_version = u"unknown"
    try:
        model = describe_model(doc)
    except Exception as ex:
        model = u"couldn't read ({})".format(ex)
    facts = [
        (u"BAD Tools", bonneytools.__version__),
        (u"When", datetime.datetime.now().strftime(u"%d %b %Y %H:%M")),
        (u"Revit", u"{} (build {})".format(HOST_APP.version, HOST_APP.build)),
        (u"pyRevit", pyrevit_version),
        (u"Python", sys.version.split()[0]),
        (u"Model", model),
    ]
    return facts + list(extra or [])


def show(tool, message, icon_dir, doc=None, trace=None, extra=None):
    """Show the problem window. trace: traceback.format_exc() for unexpected errors, else None.
    extra: more (label, value) facts, e.g. [("Start option", "The open model")]."""
    from pyrevit import forms
    from System.Windows import Clipboard, Visibility
    from bonneytools import theme

    text = details_text(tool, message, _facts(doc, extra), trace, bonneytools.EXT_ROOT)

    class ProblemWindow(forms.WPFWindow):
        def __init__(self):
            forms.WPFWindow.__init__(self, theme.load(XAML, icon_dir), literal_string=True)
            self.tool_text.Text = tool
            self.heading_text.Text = u"{} couldn't finish".format(tool)
            self.message_text.Text = message
            self.details_box.Text = text

        def toggle_details(self, sender, args):
            self.details_box.Visibility = Visibility.Visible if self.details_toggle.IsChecked else Visibility.Collapsed

        def copy_details(self, sender, args):
            try:
                Clipboard.SetText(text)
                self.copied_text.Text = u"✓  Copied. Paste it to Claude or into an email."
            except Exception:
                # The clipboard can be busy (another app holding it): open the box so it can be copied by hand.
                self.details_toggle.IsChecked = True
                self.copied_text.Text = u"Couldn't copy. Select the details below and press Ctrl+C."
            self.copied_text.Visibility = Visibility.Visible

        def close(self, sender, args):
            self.Close()

    ProblemWindow().ShowDialog()


def unexpected(tool, icon_dir, doc=None, extra=None):
    """Call inside `except Exception:`: shows the problem window with the full traceback."""
    show(tool, UNEXPECTED, icon_dir, doc=doc, trace=traceback.format_exc(), extra=extra)
