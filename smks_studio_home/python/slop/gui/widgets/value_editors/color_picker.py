from ..value_editors.python_value import PythonValueEditor, QtWidgets, QtCore, QtGui
from ... import resources


class ScreenColorPicker(QtWidgets.QDialog):

    def __init__(self):
        super(ScreenColorPicker, self).__init__(None)
        self.setWindowFlags(QtCore.Qt.Popup)
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        self.color = QtGui.QColor()
        self.dropper_pix = resources.get_icon(('icons.gui', 'dropper')).pixmap(20, 20)
        desktop = QtWidgets.QApplication.desktop()
        x, y = 0, 0
        for i in range(desktop.screenCount()):
            if desktop.screenGeometry(i).x() < x:
                x = desktop.screenGeometry(i).x()
        self.screen_pix = QtGui.QPixmap.grabWindow(desktop.winId(), x, y, desktop.width(), desktop.height()).toImage()
        self.setFixedSize(desktop.width(), desktop.height())
        self.timer = QtCore.QTimer()
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.update)

    def showEvent(self, e):
        x, y = 0, 0
        desktop = QtWidgets.QApplication.desktop()
        for i in range(desktop.screenCount()):
            if desktop.screenGeometry(i).x() < x:
                x = desktop.screenGeometry(i).x()
        self.move(x, y)
        self.timer.start()
        super(ScreenColorPicker, self).showEvent(e)

    def mouseReleaseEvent(self, event):
        self.releaseMouse()
        self.color = QtGui.QColor(self.screen_pix.pixel(event.pos()))
        self.accept()

    def keyReleaseEvent(self, event):
        if event.key() == QtCore.Qt.Key_Escape:
            self.releaseMouse()
            self.reject()

    def paintEvent(self, event):
        super(ScreenColorPicker, self).paintEvent(event)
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


class ColorDialog(QtWidgets.QColorDialog):

    @staticmethod
    def getColor(initial, parent):
        color_dialog = ColorDialog(parent)
        color_dialog.setCurrentColor(initial)
        if color_dialog.exec_() == QtWidgets.QDialog.Accepted:
            return color_dialog.currentColor()
        return QtGui.QColor()

    def __init__(self, show_alpha=False, parent=None):
        super(ColorDialog, self).__init__(parent)

        options = QtWidgets.QColorDialog.DontUseNativeDialog
        if show_alpha:
            options = QtWidgets.QColorDialog.ShowAlphaChannel
        self.setOptions(options)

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

    def handle_screen_pick(self, dialog):
        self.setCurrentColor(dialog.color)

    def show_pipette(self):
        dialog = ScreenColorPicker()
        dialog.accepted.connect(lambda _dialog=dialog: self.handle_screen_pick(_dialog))
        dialog.show()

    def closeEvent(self, event):
        print self.result()
        super(ColorDialog, self).closeEvent(event)


class ColorPicker(PythonValueEditor):
    '''
    Accepts values like: (float, float, float)
    '''
    _SHOW_ALPHA = False

    def __init__(self, app, widget_parent):
        super(ColorPicker, self).__init__(app, widget_parent)
        self.dialog = ColorDialog(self._SHOW_ALPHA, self.parentWidget())
        self.dialog.accepted.connect(self.handle_dialog_color)
        self.dialog.finished.connect(self.handle_dialog_color)

    def _after_set(self):
        initial = self._to_qcolor(self._value)
        self.dialog.setCurrentColor(initial)
        self.dialog.exec_()

    def handle_dialog_color(self):
        color = self.dialog.currentColor()
        if color is None or not color.isValid():
            return
        self._set_value(self._from_qcolor(color))

    def _to_qcolor(self, value):
        '''
        Returns a QColor corresponding to the given value.
        '''
        if value is None:
            return QtGui.QColor()
        try:
            ret = QtGui.QColor(*value)
        except TypeError:
            ret = QtGui.QColor()
        return ret

    def _from_qcolor(self, color):
        '''
        Returns the value the editor would set when choosing this color.
        '''
        ret = color.getRgbF()
        if self._SHOW_ALPHA:
            ret += (color.alphaF(),)
        return ret


class AColorPicker(ColorPicker):
    '''
    Accepts values like: ((float, float, float), float)
    '''
    _SHOW_ALPHA = True


class HexColorLineEdit(QtWidgets.QLineEdit):

    def __init__(self, dialog, color):
        super(HexColorLineEdit, self).__init__(dialog)
        self._sync = True
        self._dialog = dialog
        self._dialog.currentColorChanged.connect(self.on_dialog_color_change)
        self.textEdited.connect(self.on_edit)
        self.set_color(color)

    def set_color(self, color):
        self.setText(color.name())

    def on_dialog_color_change(self, color):
        if self._sync:
            self.set_color(color)

    def on_edit(self):
        self._sync = False
        color = QtGui.QColor()
        text = self.text().strip()
        if not text.startswith('#') or len(text) == 7:
            color.setNamedColor(self.text())
            if color.isValid():
                self._dialog.setCurrentColor(color)
        self._sync = True
