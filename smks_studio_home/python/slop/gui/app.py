'''


'''

from .models import tree

from ..gui.qt import QtCore, QtWidgets

from ..app.abstract_app import AbstractApp

class App(AbstractApp):
    
    def __init__(self, resources, title, argv=[]):
        super(App, self).__init__(resources, title, argv)

        if argv:
            self.cmds.io.open(argv[-1], force=True)
        else:
            self.cmds.io.new()

    def has_gui(self):
        return True
