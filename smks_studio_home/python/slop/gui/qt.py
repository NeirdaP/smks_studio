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
        from PySide import QtCore, QtGui
    except ImportError:
        from PyQt4 import QtCore, QtGui

    return QtCore, QtGui

QtCore, QtGui = import_qt()
