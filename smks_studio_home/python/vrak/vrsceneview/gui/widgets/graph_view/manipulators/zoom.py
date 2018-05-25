'''


'''

from ....qt import QtGui, QtCore

from .base import Manipulator

class _ZoomManipulator(Manipulator):

    def __init__(self):
        super(_ZoomManipulator, self).__init__()
        self._zoom_factor_base = 1.0015

    def set_zoom_factor_base(self, zoom_factor_base):
        self._zoom_factor_base = zoom_factor_base

    def do_zoom(self, view, states, factor):
        view.scale(factor, factor)
        view.centerOn(states.target_scene_pos)
        
        viewport_center = view.mapFromScene(states.target_scene_pos) - states.delta_viewport_pos
        view.centerOn(view.mapToScene(viewport_center))

class WheelZoom(_ZoomManipulator):

    def __init__(self):
        super(WheelZoom, self).__init__()
        self.set_event_types(QtCore.QEvent.Wheel)

    def eventFilter(self, view, wheel_event, states):
        if wheel_event.orientation() == QtCore.Qt.Vertical:
            angle = wheel_event.delta()
            factor = pow(self._zoom_factor_base, angle)
            self.do_zoom(view, states, factor)
            return False # Do not let the event propagate to the scene
        return True

class SlideZoom(_ZoomManipulator):

    def __init__(self):
        super(SlideZoom, self).__init__()
        self.set_zoom_factor_base(1.002)

        self.set_event_types(QtCore.QEvent.MouseMove)
        self.set_modifiers(QtCore.Qt.AltModifier)
        self.set_mouse_buttons(QtCore.Qt.RightButton)

    def eventFilter(self, view, mouse_event, states):
        factor = pow(self._zoom_factor_base, -states.delta_x)
        self.do_zoom(view, states, factor)
        return False # Do not let the event propagate to the scene
