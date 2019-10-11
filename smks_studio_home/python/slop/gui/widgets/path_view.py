'''



'''

raise Exception('OBSOLET PACKAGE')

#from ..qt import QtCore, QtWidgets
#
#from ...app.view import ViewMixin
#
#class PathView(QtGui.QWidget, ViewMixin):
#    def __init__(self, app, parent):
#        QtGui.QWidget.__init__(self, parent)
#        # Ommiting the model_style in the View constructor disable the creation/usage of a qt model:
#        ViewMixin.__init__(self, app)
#            
#        self.setLayout(QtGui.QHBoxLayout())
#        self.layout().setContentsMargins(0,0,0,0)
#        self._le = QtGui.QLineEdit('', self)
#        self._le.returnPressed.connect(self._on_set_path)
#        self.layout().addWidget(self._le)
#
#    def set_channel(self, channel):
#        ViewMixin.set_channel(self, channel)
#        self._update()
#        
#    def update_all(self):
#        ViewMixin.update_all(self)
#        self._update()
#        
#    def receive_event(self, event):
#        ViewMixin.receive_event(self, event)
#        
#        if event.event_type == 'UPDATE' and event.data_name == 'current':
#            self._update()
#            return
#    
#    def _update(self, item_id=None):
##        if self.ctrl() is None:
##            self._le.clear()
##            return
#        
#        if item_id is None:
#            ctrl = self.ctrl()
#            if ctrl is not None:
#                item_id = ctrl.get_current(self.channel())
#            if item_id is not None:
#                self._le.setText(str(item_id))
#            else:
#                self._le.clear()
#        else:
#            self._le.setText(item_id)
#            
#    def _on_set_path(self):
#        print 'SET PATH', self._le.text()
#        if self.ctrl() is None:
#            return
#        item_id = str(self._le.text()).strip()
#        try:
#            item_id = eval(item_id)
#        except:
#            pass
#        self.ctrl().set_current(self.channel(), item_id)
#    
#    