
from kabaret.app.ui.gui.widgets.editors.bool_value import BoolValueEditor
from smks_studio.utils import color
from qtpy import QtWidgets, QtCore, QtGui

import copy


class SmksBoolEditor(BoolValueEditor):

    """
    Implemented to have toggle buttons instead of simple checkboxes
    """

    def __init__(self, parent, options):
        super(SmksBoolEditor, self).__init__(parent, options)

        self.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))

        self.primary_color = QtGui.QColor(QtCore.Qt.white)
        self.secondary_color = QtGui.QColor(color.SILVER_CHALICE)

        self.enabled_bg_color = QtGui.QColor(color.PRIMARY_COLOR)
        self.disabled_bg_color = QtGui.QColor(color.SECONDARY_COLOR)

        self._current_bg_color = self.disabled_bg_color

        self.bg_animation = QtCore.QPropertyAnimation(self, b"background_color")
        self.bg_animation.setDuration(300)
        self.bg_animation.setStartValue(self.disabled_bg_color)
        self.bg_animation.setEndValue(self.enabled_bg_color)
        toggle_height = 22
        toggle_width = 40

        self.setMaximumSize(toggle_width, toggle_height)
        self.radius = int(self.height() / 2)
        self.circle_margin = int(self.radius / 5)

        self.circle_y_center = self.y() + self.radius
        self.disabled_point = QtCore.QPoint(self.x() + self.radius, self.circle_y_center)
        self.enabled_point = QtCore.QPoint(self.x() + self.width() - self.radius, self.circle_y_center)
        self.current_x_pos = self.disabled_point.x()

        self.switch_speed = 8
        self.switching = False
        self.timer = QtCore.QTimer()
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.switch_transition)
        self.stateChanged.connect(self.on_state_changed)
        QtCore.QTimer.singleShot(0, self.init_start_pos)

    def get_background_color(self):
        """
        :rtype: QtGui.Qt.QColor
        """
        return self._current_bg_color

    def set_background_color(self, background_color):
        """
        :param QtGui.Qt.QColor  background_color:
        """
        self._current_bg_color = background_color
        self.update()

    background_color = QtCore.Property(QtGui.QColor, get_background_color, set_background_color)

    def init_start_pos(self):
        if self.isChecked():
            self.current_x_pos = self.enabled_point.x()
            self._current_bg_color = self.enabled_bg_color
        else:
            self.current_x_pos = self.disabled_point.x()
            self._current_bg_color = self.disabled_bg_color

    def on_state_changed(self):
        """
        Trigger switching animation for color and circle pos
        """
        self.switching = True
        self.timer.start()
        self.bg_animation.setStartValue(self._current_bg_color)
        if self.isChecked():
            self.bg_animation.setEndValue(self.enabled_bg_color)
        else:
            self.bg_animation.setEndValue(self.disabled_bg_color)
        self.bg_animation.start()

    def switch_transition(self):
        """
        Updates the color of background and position of circle
        """
        if self.switching:
            if self.isChecked():
                self.current_x_pos += self.switch_speed
                if self.current_x_pos >= self.enabled_point.x():
                    self.current_x_pos = self.enabled_point.x()
                    self.switching = False
            else:
                self.current_x_pos -= self.switch_speed
                if self.current_x_pos <= self.disabled_point.x():
                    self.current_x_pos = self.disabled_point.x()
                    self.switching = False

            self.update()
        else:
            self.timer.stop()

    def apply(self):
        super(SmksBoolEditor, self).apply()

    def mouseReleaseEvent(self, event):
        if not self.isEnabled():
            return
        self.click()

    def sizeHint(self):
        return self.maximumSize()

    def paintEvent(self, event):
        # Initialize options with app settings
        painter = QtWidgets.QStylePainter(self)

        # Set antialiasing
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setPen(QtGui.QPen(QtCore.Qt.NoPen))

        # Background
        toggle_rect = self.rect()
        painter.setBrush(QtGui.QBrush(
            self.background_color if self.isEnabled() else self.background_color.darker()
        ))
        painter.drawRoundedRect(toggle_rect, toggle_rect.height()/2, toggle_rect.height()/2)

        # Center of circle
        center = QtCore.QPoint(self.current_x_pos, self.radius)

        # Main circle
        outer_gradient = QtGui.QLinearGradient(
            center.x(),
            center.y(),
            center.x() + self.radius,
            center.y() + self.radius
        )
        outer_gradient.setColorAt(
            0, self.primary_color if self.isEnabled() else self.primary_color.darker()
        )
        outer_gradient.setColorAt(
            1, self.secondary_color if self.isEnabled() else self.primary_color.darker()
        )
        painter.setBrush(outer_gradient)
        painter.drawEllipse(center, self.radius - self.circle_margin, self.radius - self.circle_margin)

        # Inner circle
        inner_radius = self.radius - self.circle_margin * 2
        inner_gradient = QtGui.QLinearGradient(
            center.x() - inner_radius,
            center.y() - inner_radius,
            center.x(),
            center.y()
        )
        inner_gradient.setColorAt(
            1, self.primary_color if self.isEnabled() else self.primary_color.darker()
        )
        inner_gradient.setColorAt(
            0, self.secondary_color if self.isEnabled() else self.primary_color.darker()
        )
        painter.setBrush(inner_gradient)
        painter.drawEllipse(center, inner_radius, inner_radius)





