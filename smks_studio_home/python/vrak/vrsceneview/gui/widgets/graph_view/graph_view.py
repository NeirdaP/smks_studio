'''


'''

from ...qt import QtCore, QtWidgets

from .manipulators import base
from .manipulators import zoom
from .manipulators import pan

class GraphView(QtWidgets.QGraphicsView):
    
    def __init__(self, parent):
        super(GraphView, self).__init__(parent)

        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)

        manips = base.Manipulators(
            self,
            #zoom.WheelZoom(), DOES NOT WORK AT ALL !
            zoom.SlideZoom(),
            pan.Pan(),
        )

        
    def setScene(self, graph_scene):
        super(GraphView, self).setScene(graph_scene)
        graph_scene.load()
        