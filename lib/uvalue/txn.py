# -*- coding: utf-8 -*-
"""One transaction that deletes warnings automatically. Errors roll back and raise (same as param.txn;
each tool keeps its own copy). Ctrl+Z in Revit undoes the whole change in one step."""
from Autodesk.Revit.DB import (
    FailureProcessingResult,
    FailureSeverity,
    IFailuresPreprocessor,
    Transaction,
)


class _SwallowWarnings(IFailuresPreprocessor):
    def PreprocessFailures(self, accessor):
        for message in accessor.GetFailureMessages():
            if message.GetSeverity() == FailureSeverity.Warning:
                accessor.DeleteWarning(message)
        return FailureProcessingResult.Continue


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
