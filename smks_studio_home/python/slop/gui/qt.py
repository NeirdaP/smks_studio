'''


'''

def _deal_with_pyqt_variant(value):
    '''
    Try to convert QVariant to a python object.
    PyQt needs this to act like PySide.
    '''
    #print 'X----------->> PyQt!!', repr(value)
    try:
        # If it's a QVariant we can:
        value = value.toPyObject()
    except:
        pass
    #print 'X----------->> value:', repr(value)

    # The QVariant seems to return a QString sometimes:
    if 'QString' in repr(value):
        #print 'X----------->> QSting!!', repr(str(value))
        value = str(value)
    return value

def import_qt():
    try:
        from qtpy import QtCore, QtWidgets, QtGui
    except ImportError:
        print "----" * 3 + "WARNING: Deprecated PyQt" + "----" * 3
        from PyQt4 import QtCore, QtWidgets, QtGui

    return QtCore, QtWidgets, QtGui

QtCore, QtWidgets, QtGui = import_qt()
