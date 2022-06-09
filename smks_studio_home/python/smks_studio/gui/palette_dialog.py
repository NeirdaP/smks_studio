from qtpy import QtWidgets, QtGui, QtCore

from kabaret.app import resources

from .utils.color_button import ColorEditButton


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
        self.alternate_base_btn = self.make_btn(QtGui.QPalette.AlternateBase)
        layout.addRow('Alternate Table Color', self.alternate_base_btn)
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

    def change_color(self, color_role, color):
        self.palette.setColor(color_role, color)
        self.apply()

    def make_btn(self, color_role):
        import functools
        btn = ColorEditButton(QtGui.QColor(self.palette.color(color_role)))
        btn.color_changed.connect(functools.partial(self.change_color,color_role))
        return btn
