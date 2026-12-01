# -*- coding: utf-8 -*-
"""Record Revit pop-ups that appear while Handover works in the background.

Opening a model through the API normally doesn't show the dialogs you'd see
opening it by hand. If one does appear, its id goes into the transmittal log,
so it can be added to AUTO_DISMISS after the pilot. Until then, nothing is
dismissed blindly: clicking the wrong button could cancel the open or discard work.
"""

# DialogId -> button result to press automatically. Fill this in from pilot logs, e.g.
#   "TaskDialog_Unresolved_References": 1002   (example only; check the id in the log first)
AUTO_DISMISS = {}


class Watch(object):
    def __init__(self, uiapp):
        self.uiapp = uiapp
        self.seen = []
        self._handler = self._on_dialog  # keep one object so -= removes the same handler

    def _on_dialog(self, sender, args):
        dialog_id = args.DialogId or "unnamed dialog"
        self.seen.append(dialog_id)
        if dialog_id in AUTO_DISMISS:
            args.OverrideResult(AUTO_DISMISS[dialog_id])

    def __enter__(self):
        if self.uiapp is not None:
            self.uiapp.DialogBoxShowing += self._handler
        return self

    def __exit__(self, *exc):
        if self.uiapp is not None:
            self.uiapp.DialogBoxShowing -= self._handler
        return False
