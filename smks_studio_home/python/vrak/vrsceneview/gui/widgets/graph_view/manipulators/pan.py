'''


'''

from ....qt import QtCore

from .base import Manipulator

class Pan(Manipulator):

    def __init__(self):
        super(Pan, self).__init__()
        self._zoom_factor_base = 1.002

        self.set_event_types(QtCore.QEvent.MouseMove)
        self.set_modifiers(QtCore.Qt.AltModifier)
        self.set_mouse_buttons(QtCore.Qt.LeftButton)

    def set_zoom_factor_base(self, zoom_factor_base):
        self._zoom_factor_base = zoom_factor_base

    def eventFilter(self, view, mouse_event, states):
        hsb = view.horizontalScrollBar()
        hsb.setValue(hsb.value()+states.delta_x)

        vsb = view.verticalScrollBar()
        vsb.setValue(vsb.value()+states.delta_y)

        return False # Do not let the event propagate to the scene

