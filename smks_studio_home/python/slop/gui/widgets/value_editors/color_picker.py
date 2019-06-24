from ..value_editors.python_value import PythonValueEditor, QtWidgets, QtCore, QtGui


class ColorPicker(PythonValueEditor):
    '''
    Accepts values like: (float, float, float)
    '''
    _SHOW_ALPHA = False

    def __init__(self, app, widget_parent):
        super(ColorPicker, self).__init__(app, widget_parent)
        self.dialog = QtWidgets.QColorDialog(self.parentWidget())

    def _after_set(self):

        options = QtWidgets.QColorDialog.DontUseNativeDialog
        if self._SHOW_ALPHA:
            options = QtWidgets.QColorDialog.ShowAlphaChannel

        initial = self._to_qcolor(self._value)
        self.dialog.setCurrentColor(initial)
        self.dialog.setOptions(options)
        extra_lo = QtWidgets.QHBoxLayout()
        picker = ScreenColorPicker(self.dialog)
        extra_lo.addWidget(picker)
        hexcol = HexColorLineEdit(self.dialog, initial)
        extra_lo.addWidget(hexcol)
        self.dialog.layout().addLayout(extra_lo)
        self.dialog.accept.connect(self.handle_dialog_color)
        self.dialog.show()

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


class ScreenColorPicker(QtWidgets.QToolButton):

    def __init__(self, dialog):
        super(ScreenColorPicker, self).__init__(dialog)
        self.setText('Pick...')
        self._dialog = dialog
        self._picking = False
        self.clicked.connect(self.on_click)

    def start_pick(self):
        self.setText('<Picking>')
        self._picking = True
        self.grabMouse(QtCore.Qt.CrossCursor)
        self.grabKeyboard()
        self.setMouseTracking(True)

    def stop_pick(self):
        self.setText('Pick...')
        self._picking = False
        self.releaseMouse()
        self.releaseKeyboard()
        self.setMouseTracking(False)

    def on_click(self):
        self.start_pick()

    def get_screen_color(self, point):
        try:
            desktop = QtWidgets.QApplication.desktop()
            screen_pix = QtGui.QPixmap.grabWindow(
                desktop.winId(), point.x(), point.y(), 1, 1
            )
            return QtGui.QColor(screen_pix.toImage().pixel(0,0))
        except:
            import traceback
            traceback.print_exc()
            return QtGui.QColor()

    def mouseReleaseEvent(self, e):
        if self._picking:
            self._dialog.setCurrentColor(self.get_screen_color(e.globalPos()))
            self.stop_pick()
        super(ScreenColorPicker, self).mouseReleaseEvent(e)

    def keyPressEvent(self, e):
        if self._picking:
            if e.key() == QtCore.Qt.Key_Escape:
                self.stop_pick()
            elif e.key() in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                self._dialog.setCurrentColor(self.get_screen_color(e.globalPos()))
                self.stop_pick()
            e.accept()
            return
        super(ScreenColorPicker, self).keyPressEvent(e)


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
