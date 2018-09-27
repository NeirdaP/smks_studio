'''



'''

from ..qt import QtCore, QtWidgets, QtGui

from ...app.view import ViewMixin

class EventLog(QtWidgets.QWidget, ViewMixin):
    def __init__(self, app, parent=None):
        QtWidgets.QWidget.__init__(self, parent)
        ViewMixin.__init__(self, app)

        menubar = QtWidgets.QMenuBar(self)
        log_menu = menubar.addMenu('Log')
        log_menu.addAction('Clear', self.clear)
            
        self._txt = QtWidgets.QPlainTextEdit(self)
        self._txt.setLineWrapMode(self._txt.NoWrap)
        font = QtGui.QFont("monospace", 8, QtGui.QFont.Normal)
        font.setStyleHint(QtGui.QFont.TypeWriter)
        self._txt.document().setDefaultFont(font)
        
        self.setLayout(QtWidgets.QVBoxLayout())
        self.layout().setContentsMargins(0,0,0,0)
        
        self.layout().setMenuBar(menubar)
        self.layout().addWidget(self._txt)
    
    def clear(self):
        self._txt.clear()

    def accept_event(self, event):
        return True
    
    def receive_event(self, event):
        if not self.isVisible():
            return
        self._txt.appendPlainText(
            '%-8s %s %r (from %s)'%(event.event_type, event.data_id, event.data, event.source)
        ) 
        