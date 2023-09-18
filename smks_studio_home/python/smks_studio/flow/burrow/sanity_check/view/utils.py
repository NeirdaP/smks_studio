from qtpy import QtCore
from contextlib import contextmanager


@contextmanager
def block_method_signals(qt_object):
    """
    Block any Qt signals.
    Should be implemented using the 'with' statement.
    """
    qt_object.blockSignals(True)
    yield
    qt_object.blockSignals(False)


class WidgetStates:
    _unchecked = None
    _checked = None

    @classmethod
    def unchecked(cls):
        if not cls._unchecked:
            cls._unchecked = QtCore.Qt.CheckState.Unchecked

        return cls._unchecked

    @classmethod
    def checked(cls):
        if not cls._checked:
            cls._checked = QtCore.Qt.CheckState.Checked

        return cls._checked
