
from kabaret.app.ui.gui.widgets.editors.bool_value import BoolValueEditor
from smks_studio.utils import color
from qtpy import QtWidgets, QtCore, QtGui

import copy


class SmksBoolEditor(BoolValueEditor):

    """
    Implemented to have toggle buttons instead of simple checkboxes
    """
    def __init__(self, parent, name):
        super(SmksBoolEditor, self).__init__(parent, name)
        self.setCheckable(True)

        self.primary_color = QtCore.Qt.white
        self.secondary_color = QtGui.QColor(color.SECONDARY_COLOR)

        self.enabled_bg_color = QtGui.QColor(color.PRIMARY_COLOR)
        self.disabled_bg_color = QtGui.QColor(color.SECONDARY_COLOR)

        self._current_bg_color = self.disabled_bg_color

        self.bg_animation = QtCore.QPropertyAnimation(self, b"background_color")
        self.bg_animation.setDuration(300)
        self.bg_animation.setStartValue(self.disabled_bg_color)
        self.bg_animation.setEndValue(self.enabled_bg_color)
        self.toggle_height = 25
        self.toggle_width = 50
        self.circle_margin = 2
        self.setMaximumSize(self.toggle_width, self.toggle_height)
        self.radius = int(self.height() / 2)
        self.disabled_point = QtCore.QPoint(self.x() + self.radius, self.y() + self.radius)
        self.enabled_point = QtCore.QPoint(self.x() + self.width() - self.radius, self.y() + self.radius)
        self.current_x_pos = self.disabled_point.x()

        self.switch_speed = 8
        self.switching = False
        self.timer = QtCore.QTimer()
        self.timer.setInterval(50)
        self.timer.timeout.connect(self.switch_transition)

        QtCore.QTimer.singleShot(0, self.init_start_pos)

    def get_background_color(self):
        return self._current_bg_color

    def set_background_color(self, background_color):

        self._current_bg_color = background_color
        self.update()

    background_color = QtCore.Property(QtGui.QColor, get_background_color, set_background_color)

    def init_start_pos(self):
        if self.isChecked():
            self.current_x_pos = self.enabled_point.x()
            self._current_bg_color = self.enabled_bg_color

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.setChecked(not self.isChecked())
            self.switching = True
            self.timer.start()
            self.bg_animation.setStartValue(self._current_bg_color)
            if self.isChecked():
                self.bg_animation.setEndValue(self.enabled_bg_color)
            else:
                self.bg_animation.setEndValue(self.disabled_bg_color)
            self.bg_animation.start()

        super(SmksBoolEditor, self).mousePressEvent(event)

    def switch_transition(self):
        if self.switching:
            if self.switching and self.isChecked():
                self.current_x_pos += self.switch_speed
                if self.current_x_pos >= self.enabled_point.x():
                    self.current_x_pos = self.enabled_point.x()
                    self.switching = False
            elif self.switching and not self.isChecked():
                self.current_x_pos -= self.switch_speed
                if self.current_x_pos <= self.disabled_point.x():
                    self.current_x_pos = self.disabled_point.x()
                    self.switching = False

            self.update()
        else:
            self.timer.stop()

    def mouseMoveEvent(self, event):
        self.setCursor(QtGui.QCursor(QtCore.Qt.PointingHandCursor))
        super(SmksBoolEditor, self).mouseMoveEvent(event)

    def paintEvent(self, event):

        # Initialize options with app settings
        painter = QtWidgets.QStylePainter(self)

        # Set antialiasing
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setPen(QtGui.QPen(QtCore.Qt.NoPen))

        # Background
        toggle_rect = self.rect()
        painter.setBrush(QtGui.QBrush(self.background_color))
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
        outer_gradient.setColorAt(0, self.primary_color)
        outer_gradient.setColorAt(1, self.secondary_color)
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
        inner_gradient.setColorAt(0, self.secondary_color)
        inner_gradient.setColorAt(1, self.primary_color)
        painter.setBrush(inner_gradient)
        painter.drawEllipse(center, inner_radius, inner_radius)





