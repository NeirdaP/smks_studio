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

    @staticmethod
    def getColor(initial, parent):
        color_dialog = SmksColorDialog(parent)
        color_dialog.setCurrentColor(initial)
        if color_dialog.exec_() == QtWidgets.QDialog.Accepted:
            return color_dialog.currentColor()
        return QtGui.QColor()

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


class PaletteDialog(QtWidgets.QDialog):

    def __init__(self, parent):
        super(PaletteDialog, self).__init__(parent)
        layout = QtWidgets.QFormLayout()
        self.setLayout(QtWidgets.QVBoxLayout())
        self.layout().addLayout(layout)
        self.palette = QtGui.QPalette(QtWidgets.QApplication.instance().palette())

        self.highlight_btn = self.make_btn(QtGui.QPalette.Highlight)
        layout.addRow('Highlight', self.highlight_btn)
        self.highlighted_text_btn = self.make_btn(QtGui.QPalette.HighlightedText)
        layout.addRow('Highlighted Text', self.highlighted_text_btn)
        self.window_btn = self.make_btn(QtGui.QPalette.Window)
        layout.addRow('Window, Background', self.window_btn)
        self.window_text_btn = self.make_btn(QtGui.QPalette.WindowText)
        layout.addRow('Window Text', self.window_text_btn)
        self.base_btn = self.make_btn(QtGui.QPalette.Base)
        layout.addRow('Text Field, Table, FormInput Field, ...', self.base_btn)
        self.text_btn = self.make_btn(QtGui.QPalette.Text)
        layout.addRow('Text', self.text_btn)
        self.light_btn = self.make_btn(QtGui.QPalette.Light)
        layout.addRow('Hover HighLight', self.light_btn)
        self.midlight_btn = self.make_btn(QtGui.QPalette.Midlight)
        layout.addRow('Medium Light', self.midlight_btn)
        self.mid_btn = self.make_btn(QtGui.QPalette.Mid)
        layout.addRow('Banner', self.mid_btn)
        self.dark_btn = self.make_btn(QtGui.QPalette.Dark)
        layout.addRow('Border and Scrollbar', self.dark_btn)
        self.button_btn = self.make_btn(QtGui.QPalette.Button)
        layout.addRow('Button', self.button_btn)
        self.button_text_btn = self.make_btn(QtGui.QPalette.ButtonText)
        layout.addRow('Button Text', self.button_text_btn)

        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel |
                                             QtWidgets.QDialogButtonBox.Apply)
        buttons.clicked.connect(lambda button: button == buttons.button(QtWidgets.QDialogButtonBox.Apply)
                                               and self.apply())
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.layout().addWidget(buttons)
        self.adjustSize()
        self.apply_callback = []

    def add_apply_callback(self, callback):
        self.apply_callback.append(callback)

    def apply(self):
        for callback in self.apply_callback:
            callback()

    def make_btn(self, color_role):
        pixmap = QtGui.QPixmap(64, 64)
        pixmap.fill(QtGui.QColor(self.palette.color(color_role)))
        btn = QtWidgets.QPushButton()
        btn.setIcon(QtGui.QIcon(pixmap))
        btn.clicked.connect(lambda: self._change_color(btn, color_role))
        return btn

    def _change_color(self, btn, color_role):
        color = SmksColorDialog.getColor(self.palette.color(color_role), self)
        if color.isValid():
            self.palette.setColor(color_role, color)
            pixmap = QtGui.QPixmap(64, 64)
            pixmap.fill(QtGui.QColor(self.palette.color(color_role)))
            btn.setIcon(QtGui.QIcon(pixmap))