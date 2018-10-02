'''



'''

#from ..qt import QtCore, QtWidgets

        
class ValueEditor(object):
    
    def __init__(self, app):
        super(ValueEditor, self).__init__()
        self._app = app
        
        self._value = None
    
    def init(self):
        pass
    
    def widget(self):
        return self
    
    def _set_value(self, value):
        self._value = value
        
    def set_value(self, value):
        self._set_value(value)
        self._after_set()
    
    def _after_set(self):
        pass
    
    def _before_get(self):
        pass
    
    def _get_value(self):
        return self._value
    
    def get_value(self):
        self._before_get()
        return self._get_value()
            
        