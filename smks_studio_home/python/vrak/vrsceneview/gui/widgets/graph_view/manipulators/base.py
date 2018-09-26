'''


'''


from ....qt import QtWidgets, QtCore

class ManipulatorStates(object):

    def __init__(self):
        super(ManipulatorStates, self).__init__()

        self.track = False

        self.press_pos = QtCore.QPointF()
        self.press_scene_pos = QtCore.QPointF()

        self.target_scene_pos = QtCore.QPointF()
        self.target_viewport_pos = QtCore.QPoint()
        self.delta_x = 0
        self.delta_y = 0
        self.total_delta_x = 0
        self.total_delta_y = 0
        self.delta_viewport_pos = QtCore.QPoint()

class Manipulators(QtCore.QObject):

    _skiped_event_types = [
        QtCore.QEvent.WinIdChange
    ]
    try:
        _skiped_event_types.append(QtCore.QEvent.Destroy)
    except AttributeError:
        # old PyQt do not define this event
        pass
            
    def __init__(self, view, *manipulators):
        #self._enabled = False
        super(Manipulators, self).__init__(view)
        
        self._enabled = True
        self._states = ManipulatorStates()
        self._manipulators = manipulators # tuple of Manipulator

        self._view = view       # QtWidgets.QGraphicsView
        self._viewport = view.viewport()
        self._view.setMouseTracking(True)

        self._view.destroyed.connect(self.disable)
        self._viewport.installEventFilter(self)

    def disable(self):
        self._enabled = False

    def ensable(self):
        self._enabled = True

    def _reset_states(self, pos):
        self._states.press_pos = pos
        self._states.press_scene_pos = self._view.mapToScene(pos)

        self._states.target_viewport_pos = pos
        self._states.target_scene_pos = self._view.mapToScene(pos)

        self._states.total_delta_x = 0
        self._states.total_delta_y = 0
        self._states.delta_x = 0
        self._states.delta_y = 0

        self._states.delta_viewport_pos = QtCore.QPoint()

    def _update_states(self, pos):
        delta = self._states.target_viewport_pos-pos

        self._states.target_viewport_pos = pos
        self._states.target_scene_pos = self._view.mapToScene(pos)
        self._states.delta_x = delta.x()
        self._states.delta_y = delta.y()
        self._states.total_delta_x += delta.x()
        self._states.total_delta_y += delta.y()

        self._states.delta_viewport_pos = self._states.target_viewport_pos - QtCore.QPoint(
            self._viewport.width()/2.0,
            self._viewport.height()/2.0
        )

    def eventFilter(self, object, event):
        if event.type() in self._skiped_event_types:
            # To avoid the failing assertion on widget delete or app close
            return False            
        assert object == self._viewport, 'Manipulators filtering event one wrong QObject'

        if not self._enabled:
            return False

        if event.type() in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.KeyPress):
            if not self._states.track:
                self._reset_states(event.pos())
                self._states.track = True

        elif event.type() == QtCore.QEvent.MouseButtonRelease:
            if not QtWidgets.QApplication.mouseButtons():
                self._states.track = False

        elif event.type() ==  QtCore.QEvent.Wheel:
            self._reset_states(event.pos())
            
        elif event.type() == QtCore.QEvent.MouseMove:
            if self._states.track:
                self._update_states(event.pos())

        result = False
        for manipulator in self._manipulators:
            if manipulator.accept_event(event):
                result = result or manipulator.eventFilter(self._view, event, self._states)
        return result

class Manipulator(object):

    def __init__(self):
        self._modifiers = None # QtCore.Qt.KeyboardModifiers (like QtCore.Qt.ControlModifier)
        self._mouse_buttons = None # QtCore.Qt.MouseButtons (like QtCore.Qt.RightButton)
        self._event_types = [] # list of QtCore.QEvent.Type values (like QtCore.QEvent.Wheel)

        super(Manipulator, self).__init__()
        
    def set_event_types(self, *event_types):
        self._event_types = event_types

    def set_mouse_buttons(self, mouse_buttons):
        self._mouse_buttons = mouse_buttons

    def set_modifiers(self, modifiers):
        self._modifiers = modifiers

    def accept_event(self, event):
        return (
            (
                self._modifiers is None 
                or QtWidgets.QApplication.keyboardModifiers() == self._modifiers
            ) and (
                self._mouse_buttons is None
                or
                QtWidgets.QApplication.mouseButtons() == self._mouse_buttons
            ) and (
                event.type() in self._event_types
            )
        )

    def eventFilter(event, states):
        raise NotImplementedError
