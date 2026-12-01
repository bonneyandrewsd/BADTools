# -*- coding: utf-8 -*-
"""The About window: version, what each tool does, Check for updates, Report a problem.

is_dev_copy() and find_pyrevit() are plain Python (tested in tests/test_about.py);
everything that needs Revit or WPF is imported inside show().
"""
import os

import bonneytools

XAML = os.path.join(os.path.dirname(__file__), "AboutWindow.xaml")
_ICONS = os.path.join(bonneytools.EXT_ROOT, "BAD Tools.tab", "About.panel", "About.pushbutton")

DEV_MESSAGE = u"This is a development copy. Pull the latest in GitHub Desktop, then click pyRevit ▸ Reload."
UPDATED_MESSAGE = u"Updated. Click pyRevit ▸ Reload to use the new version."
CHECKING_MESSAGE = u"Checking for updates…"
FAILED_MESSAGE = u"The update didn't work:"
FAILED_HINT = u"Close Revit and run Install BAD Tools.bat again to update."
NO_PYREVIT_MESSAGE = u"The update didn't work: pyRevit's command-line tool wasn't found on this PC."


def _norm(path):
    return os.path.normcase(os.path.normpath(path.rstrip("\\/")))


def is_dev_copy(ext_root, appdata):
    """True unless BAD Tools is the copy the installer put in pyRevit's Extensions folder.
    Only that copy may be updated by pyRevit; a GitHub Desktop clone is updated by pulling."""
    installed = os.path.join(appdata, "pyRevit", "Extensions", "BADTools.extension")
    return _norm(ext_root) != _norm(installed)


def find_pyrevit(appdata):
    """Path of pyrevit.exe: the first one on PATH, else the per-user install, else None."""
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        candidate = os.path.join(folder, "pyrevit.exe")
        if folder and os.path.isfile(candidate):
            return candidate
    candidate = os.path.join(appdata, "pyRevit-Master", "bin", "pyrevit.exe")
    return candidate if os.path.isfile(candidate) else None


UPDATE_ARGS = "extensions update BADTools"


def _run_update(exe, arguments=UPDATE_ARGS, timeout_ms=120000):
    """Run `pyrevit extensions update BADTools`. Returns (ok, output)."""
    from System.Diagnostics import Process, ProcessStartInfo
    info = ProcessStartInfo(exe, arguments)
    info.UseShellExecute = False
    info.CreateNoWindow = True
    info.RedirectStandardOutput = True
    info.RedirectStandardError = True
    proc = Process.Start(info)
    # Read both streams at once: reading one to the end first deadlocks when the other fills its buffer.
    out_task = proc.StandardOutput.ReadToEndAsync()
    err_task = proc.StandardError.ReadToEndAsync()
    if not proc.WaitForExit(timeout_ms):
        try:
            proc.Kill()
        except Exception:
            pass  # it may have just finished
        return False, u"pyRevit didn't finish within {} seconds.".format(timeout_ms // 1000)
    out = (out_task.Result or u"") + (err_task.Result or u"")
    return proc.ExitCode == 0, out.strip()


def show():
    from pyrevit import forms
    from System import Action
    from System.Windows import Visibility
    from System.Windows.Threading import DispatcherPriority
    from bonneytools import theme

    class AboutWindow(forms.WPFWindow):
        def __init__(self):
            forms.WPFWindow.__init__(self, theme.load(XAML, _ICONS), literal_string=True)
            self.version_text.Text = u"Version {}".format(bonneytools.__version__)

        def _say(self, text, colour):
            self.status_text.Text = text
            self.status_text.Foreground = theme.brush(self, colour)
            self.status_text.Visibility = Visibility.Visible

        def check_updates(self, sender, args):
            appdata = os.environ.get("APPDATA", "")
            if is_dev_copy(bonneytools.EXT_ROOT, appdata):
                self._say(DEV_MESSAGE, "Muted")
                return
            exe = find_pyrevit(appdata)
            if not exe:
                self._say(NO_PYREVIT_MESSAGE, "WarnText")
                return
            self._say(CHECKING_MESSAGE, "Muted")
            # Let the message paint before the (blocking, up to 2 minutes) update starts.
            self.Dispatcher.Invoke(Action(lambda: None), DispatcherPriority.Background)
            ok, out = _run_update(exe)
            if ok:
                self._say(UPDATED_MESSAGE, "Success")
            else:
                # A running Revit can lock files the update needs to replace (e.g. button icons).
                self._say(u"{} {}\n\n{}".format(FAILED_MESSAGE, out[:400], FAILED_HINT), "WarnText")

        def report_problem(self, sender, args):
            os.startfile(bonneytools.REPO_URL + "/issues")

        def close(self, sender, args):
            self.Close()

    AboutWindow().ShowDialog()
