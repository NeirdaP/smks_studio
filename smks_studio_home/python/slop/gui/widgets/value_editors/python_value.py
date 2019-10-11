'''


'''

from ..value_editor import ValueEditor as _ValueEditor
from ...qt import QtWidgets, _deal_with_pyqt_variant, QtCore, QtGui


class PythonValueEditor(QtWidgets.QLineEdit, _ValueEditor):
    
    def __init__(self, app, widget_parent):
        QtWidgets.QLineEdit.__init__(self, widget_parent)
        _ValueEditor.__init__(self, app)
    
    def _set_value(self, value):
        super(PythonValueEditor, self)._set_value(value)
        
        #print 'X-EDITOR _set_value', value, repr(value)
                
        if hasattr(value, 'to_edit_value'):
            value = value.to_edit_value()
        self.setText(str(value))

    def _before_get(self):
        '''
        No dialog here, but we use this opportunity to apply
        the line edit text to self._value
        '''
        str_value = self.text()
        str_value = _deal_with_pyqt_variant(str_value)
        
        #print '------> BEFORE GET', str_value, self._app.session().interpret_value(str_value)
        self._value = self._app.session().interpret_value(str_value)
        
