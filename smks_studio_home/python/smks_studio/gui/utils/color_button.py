from qtpy import QtWidgets, QtGui, QtCore
from kabaret.app import resources


class ColorPicker(QtWidgets.QDialog):

    def __init__(self):
        super(ColorPicker, self).__init__(None)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        self.color = QtGui.QColor()
        self.dropper_pix = resources.get_icon(('icons.gui','dropper')).pixmap(20, 20)
        desktop = QtWidgets.QApplication.desktop()
        self.screen_pix = QtGui.QPixmap.grabWindow(desktop.winId(), 0, 0, desktop.width(), desktop.height()).toImage()
        self.setFixedSize(desktop.width(), desktop.height())
        self.timer = QtCore.QTimer()
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.update)

    def showEvent(self, e):
        self.move(0, 0)
        self.timer.start()
        super(ColorPicker, self).showEvent(e)

    def mouseReleaseEvent(self, event):
        self.releaseMouse()
        self.color = QtGui.QColor(self.screen_pix.pixel(event.pos()))
        self.accept()

    def keyReleaseEvent(self, event):
        if event.key() == QtCore.Qt.Key_Escape:
            self.releaseMouse()
            self.reject()

    def paintEvent(self, event):
        super(ColorPicker, self).paintEvent(event)
        painter = QtGui.QPainter(self)
        painter.drawImage(QtCore.QPoint(0, 0), self.screen_pix)

        painter = QtGui.QPainter()
        pix = QtGui.QPixmap(60,60)
        pix.fill(QtGui.QColor(255,255,255,0))
        painter.begin(pix)
        color = QtGui.QColor(self.screen_pix.pixel(self.mapFromGlobal(self.cursor().pos())))
        painter.setBrush(color)
        painter.drawPixmap(QtCore.QPoint(30, 10), self.dropper_pix)
        painter.drawEllipse(QtCore.QPoint(45, 25), 5, 5)

        painter.end()
        self.setCursor(pix)


class SmksColorDialog(QtWidgets.QColorDialog):

    def __init__(self, parent):
        super(SmksColorDialog, self).__init__(parent)
        hbox = QtWidgets.QHBoxLayout()
        self.layout().insertLayout(self.layout().count()-1, hbox)
        html_label = QtWidgets.QLabel(self)
        html_label.setText("HTML:")
        self.color_edit = QtWidgets.QLineEdit(self)
        self.pipette_btn = QtWidgets.QPushButton(self)
        self.pipette_btn.setIcon(resources.get_icon(('icons.gui', 'dropper')))

        self.color_edit.editingFinished.connect(self.handle_color_edit)
        self.currentColorChanged.connect(self.handle_color_changed)
        self.pipette_btn.clicked.connect(self.show_pipette)

        hbox.addWidget(html_label,10)
        hbox.addWidget(self.color_edit,50)
        hbox.addStretch()
        hbox.addWidget(self.pipette_btn,10)

    def handle_color_edit(self):
        if not self.color_edit.text().startswith('#'):
            self.color_edit.setText('#'+self.color_edit.text())
        self.setCurrentColor(QtGui.QColor(self.color_edit.text()))

    def handle_color_changed(self):
        self.color_edit.setText(self.currentColor().name())

    def keyPressEvent(self, event):
        event.ignore()
        pass

    def show_pipette(self):
        dialog = ColorPicker()
        if dialog.exec_() == QtWidgets.QDialog.Accepted:
            self.setCurrentColor(dialog.color)


class ColorEditButton(QtWidgets.QPushButton):
    color_changed = QtCore.Signal(QtGui.QColor)

    def __init__(self, color=QtGui.QColor(), parent=None):
        super(ColorEditButton, self).__init__(parent)
        self._color = color

        pixmap = QtGui.QPixmap(64, 64)
        pixmap.fill(color)
        self.setIcon(QtGui.QIcon(pixmap))
        self.clicked.connect(self.edit_color)

    def color(self):
        return self._color

    def set_color(self, color):
        self._color = color
        pixmap = QtGui.QPixmap(64, 64)
        pixmap.fill(QtGui.QColor(color))
        self.setIcon(QtGui.QIcon(pixmap))

    def edit_color(self):
        color = SmksColorDialog.getColor(self._color, self)
        if color.isValid():
            self.set_color(color)
            self.color_changed.emit(color)
