
def _deal_with_pyqt_variant(value):
    '''
    Try to convert QVariant to a python object.
    PyQt needs this to act like PySide.
    '''
    try:
        # If it's a QVariant we can:
        value = value.toPyObject()
    except:
        pass

    # The QVariant seems to return a QString sometimes:
    if 'QString' in repr(value):
        value = str(value)
    return value


def import_qt():
    try:
        from qtpy import QtCore, QtWidgets, QtGui
    except ImportError:
        from PyQt4 import QtCore, QtWidgets, QtGui

    return QtCore, QtWidgets, QtGui


QtCore, QtWidgets, QtGui = import_qt()
