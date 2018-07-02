

from slop.edk.gui import QtCore, QtGui
from slop.edk.gui import GuiPlugin

from slop.gui.widgets import input_dialog

#from ..ctrl import shading

class SmksVrakGuiPlugin(GuiPlugin):
    def __init__(self):
        super(SmksVrakGuiPlugin, self).__init__()
        self._main_window = None
        self._slop = None
        print('~~~~~~~~~~~~~~SmksVrakGuiPlugin INIT' )
        
    def install(self, slop, main_window):
        print('~~~~~~~~~~~~~~SmksVrakGuiPlugin' )

# this is not needed: (use self.app and self.main_window
#        self._main_window = main_window
#        self._slop = slop
        
#        toolbar = main_window.get_toolbar('[SMKS]')
#        if toolbar is None:
#            toolbar = main_window.add_toolbar('[SMKS]')
        
#        toolbar.addAction(
#            'Shad Selected', self.shad_selected
#        )
    
#    def _do_action(self, callable):
#        inputs = callable(self._slop, None)
#        while inputs is not None:
#            dialog = input_dialog.InputDialog(self._slop, self._main_window, inputs)
#            dialog.exec_()
#            inputs = dialog.get_inputs()
#            dialog.deleteLater()
#            inputs = callable(self._slop, inputs)
    
#    def shad_selected(self):
#        raise Exception('Command not implemented')#self._do_action(shading.shade_selected)
        
    
        