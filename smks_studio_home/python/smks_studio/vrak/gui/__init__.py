

from slop.edk.gui import GuiPlugin

#from ..ctrl import shading


class SmksVrakGuiPlugin(GuiPlugin):
    def __init__(self):
        super(SmksVrakGuiPlugin, self).__init__()
        self._main_window = None
        self._slop = None
        print('~~~~~~~~~~~~~~SmksVrakGuiPlugin INIT' )
        
    def install(self, slop, main_window):
        print('~~~~~~~~~~~~~~SmksVrakGuiPlugin' )
