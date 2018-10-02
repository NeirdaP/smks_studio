'''



'''

from ..qt import QtCore, QtWidgets

from .graph_view.graph_view import GraphView
from ..models.graph_scene import TestGraphScene
from ..models.graph_vrscene import GraphVRScene

from .graph_tree import GraphTree

class MainWindow(QtWidgets.QMainWindow):

    def __init__(self):
        super(MainWindow, self).__init__()
        self.setWindowTitle('VRSceneView')

        self.graph_view = GraphView(self)
        self.setCentralWidget(self.graph_view)

        self._docks = []
        
        self.graph_tree = GraphTree(self)
        self.add_docked_widget(self.graph_tree)
        
    def load_scene(self):
        scene = TestGraphScene()
        self.graph_view.setScene(scene)
        self.graph_tree.setScene(scene)
        
    def load_pyvrscene(self, pyvrscene):
        scene = GraphVRScene(pyvrscene)
        self.graph_view.setScene(scene)
        self.graph_tree.setScene(scene)
        
    def add_docked_widget(self, widget):
        dock = QtWidgets.QDockWidget(widget.windowTitle(), self)
        dock.setWidget(widget)

        dock.setObjectName('Dock_%s_%i'%(widget.__class__.__name__, len(self._docks),))
        self._docks.append(dock)
        
        area = QtCore.Qt.LeftDockWidgetArea
        self.addDockWidget(area, dock)
        
        return dock
            