import enum

from contextlib import contextmanager
from qtpy import QtCore


"""Hold common GUI intended elements used multiple times in various parts of the program."""


@contextmanager
def block_method_signals(qt_object):
    """Block any Qt signals.
    Should be implemented using the 'with' statement.

    :param QObject qt_object: Qt object that will not emit signals
    """
    qt_object.blockSignals(True)
    yield
    qt_object.blockSignals(False)


class WidgetStates:
    """Define all possible widgets states.
    """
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


class CheckState(enum.Enum):
    """Define all possible checkboxes states.
    """
    UNCHECKED = QtCore.Qt.CheckState.Unchecked
    PARTIAL = QtCore.Qt.CheckState.PartiallyChecked
    CHECKED = QtCore.Qt.CheckState.Checked
