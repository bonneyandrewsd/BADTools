# -*- coding: utf-8 -*-
"""Transaction helpers for background documents.

Background documents have no UI, so a warning dialog would block the job.
Every transaction here deletes warnings automatically. Real errors still
roll the transaction back and raise.
"""
from Autodesk.Revit.DB import (
    FailureProcessingResult,
    FailureResolutionType,
    FailureSeverity,
    IFailuresPreprocessor,
    Transaction,
)
from Autodesk.Revit.Exceptions import ModificationOutsideTransactionException


class _SwallowWarnings(IFailuresPreprocessor):
    def PreprocessFailures(self, accessor):
        for message in accessor.GetFailureMessages():
            if message.GetSeverity() == FailureSeverity.Warning:
                accessor.DeleteWarning(message)
        return FailureProcessingResult.Continue


class QuietFailures(object):
    """While active, Revit failures in the background documents are handled without a pop-up.

    Workset deletion and model opening run Revit's own transactions, which the per-transaction
    preprocessor above never sees, so this listens to the application-wide FailuresProcessing event:
      - warnings (e.g. "Revit cannot import some of the geometry") are dismissed;
      - errors Revit offers to fix by deleting the elements involved (e.g. a dimension whose
        reference was on a removed workset) are fixed that way, and recorded in .fixed;
      - any other error undoes just that change instead of stopping the export with a Revit pop-up,
        and Revit's own description of it is recorded in .refused for the record.
    Documents that were already open (the user's own models) are never touched.
    """

    def __init__(self, app):
        self.app = app
        self.fixed = []  # descriptions of the errors fixed by deleting elements, one per failure
        self.refused = []  # descriptions of the errors that undid a change
        self._before = list(app.Documents) if app is not None else []
        self._handler = self._on_failures  # one object, so -= removes the same handler

    def _on_failures(self, sender, args):
        accessor = args.GetFailuresAccessor()
        doc = accessor.GetDocument()
        if any(doc.Equals(d) for d in self._before):
            return
        resolved = undo = False
        for message in accessor.GetFailureMessages():
            severity = message.GetSeverity()
            if severity == FailureSeverity.Warning:
                accessor.DeleteWarning(message)
            elif severity == FailureSeverity.Error and message.HasResolutionOfType(FailureResolutionType.DeleteElements):
                message.SetCurrentResolutionType(FailureResolutionType.DeleteElements)
                accessor.ResolveFailure(message)
                self.fixed.append(message.GetDescriptionText())
                resolved = True
            elif severity in (FailureSeverity.Error, FailureSeverity.DocumentCorruption):
                self.refused.append(message.GetDescriptionText())
                undo = True
        if undo:
            args.SetProcessingResult(FailureProcessingResult.ProceedWithRollBack)
        elif resolved:
            args.SetProcessingResult(FailureProcessingResult.ProceedWithCommit)

    def notes(self):
        """Lines for the record and the done screen: what Revit fixed by itself, and what it refused."""
        lines = []
        if self.fixed:
            lines.append(u"Deleted automatically because what they referred to was removed: " + _counted(self.fixed))
        if self.refused:
            lines.append(u"Revit refused a change, so that step was undone and those elements are still in the "
                         u"transmittal. Revit said: " + _counted(self.refused))
        return lines

    def __enter__(self):
        if self.app is not None:
            self.app.FailuresProcessing += self._handler
        return self

    def __exit__(self, *exc):
        if self.app is not None:
            self.app.FailuresProcessing -= self._handler
        return False


def _counted(texts):
    counts = {}
    for text in texts:
        counts[text] = counts.get(text, 0) + 1
    return u"; ".join(u"“{}” ({}×)".format(t, n) for t, n in sorted(counts.items()))


def run(doc, name, fn):
    """Run fn() inside a transaction that ignores warnings, and return its result."""
    t = Transaction(doc, name)
    options = t.GetFailureHandlingOptions()
    options.SetFailuresPreprocessor(_SwallowWarnings())
    options.SetClearAfterRollback(True)
    t.SetFailureHandlingOptions(options)
    t.Start()
    try:
        result = fn()
        t.Commit()
        return result
    except Exception:
        if t.HasStarted() and not t.HasEnded():
            t.RollBack()
        raise


def run_either_way(doc, name, fn):
    """Call fn() without a transaction, and retry inside one if Revit says it needs one.

    Some workset APIs (DeleteWorkset, SetActiveWorksetId) don't document whether
    they need an open transaction. This works whichever way Revit wants it, and
    the spike reports which way was used.
    """
    try:
        return fn()
    except ModificationOutsideTransactionException:
        return run(doc, name, fn)
