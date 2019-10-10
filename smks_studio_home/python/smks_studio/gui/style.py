import os

from qtpy import QtWidgets, QtGui, QtCore

from kabaret.app.ui.gui.styles import Style
from kabaret.app import resources


class SmksStyle(Style):
    '''
    This is to show how to add a style to the app, and make it the default one.
    Beware that a style needs more than this to be readable (tabbed dock window and
    splitters need some luvin'!)
    '''

    STYLE_NAME = 'SMKS_Style'

    def __init__(self):
        super(SmksStyle, self).__init__(SmksStyle.STYLE_NAME)
        self.targets = set()
        self.set_property('alternate_child_color', True)

    def apply(self, widget=None):
        widget = widget or QtWidgets.QApplication.instance()

        settings = QtCore.QSettings()

        QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'cooper-hewitt'))
        QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'exo-2-0'))
        QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'neris'))
        QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'inconsolata'))
        id = QtGui.QFontDatabase.addApplicationFont(resources.get('font', 'ropa-sans'))
        font = QtGui.QFont(QtGui.QFontDatabase.applicationFontFamilies(id)[0], 14)
        font = settings.value('font', font)
        widget.setFont(font)

        if settings.value('style', ''):
            QtWidgets.QApplication.setStyle(QtWidgets.QStyleFactory.create(settings.value('style')))

        settings.beginGroup('colors')

        # setup the palette
        palette = QtWidgets.QApplication.palette()
        # A color to indicate a selected item or the current item. By default, the highlight color is Qt.darkBlue.
        palette.setColor(QtGui.QPalette.Highlight, settings.value('highlight', QtGui.QColor(148, 125, 255)))
        palette.setColor(QtGui.QPalette.HighlightedText, settings.value('highlighted_text', QtGui.QColor(12, 20, 20)))
        palette.setColor(QtGui.QPalette.WindowText, settings.value('window_text', QtGui.QColor(12, 20, 20)))
        palette.setColor(QtGui.QPalette.Window, settings.value('window', QtGui.QColor(240, 240, 240)))
        palette.setColor(QtGui.QPalette.Text, settings.value('text', QtGui.QColor(12, 20, 20)))
        palette.setColor(QtGui.QPalette.Base, settings.value('base', QtGui.QColor(250, 250, 250)))
        palette.setColor(QtGui.QPalette.Dark, settings.value('dark', QtGui.QColor(158, 147, 150)))
        palette.setColor(QtGui.QPalette.Light, settings.value('light', QtGui.QColor(255, 230, 238)))
        palette.setColor(QtGui.QPalette.Mid, settings.value('mid', QtGui.QColor(156, 28, 35)))
        palette.setColor(QtGui.QPalette.Midlight, settings.value('midlight', QtGui.QColor(225, 210, 215)))
        palette.setColor(QtGui.QPalette.Button, settings.value('button', QtGui.QColor(225, 220, 225)))
        palette.setColor(QtGui.QPalette.ButtonText, settings.value('button_text', QtGui.QColor(12, 20, 20)))

        settings.endGroup()

        widget.setPalette(palette)

        if widget is QtWidgets.QApplication.instance():
            self.apply_css(widget, self.get_css())

        self.targets.add(widget)

    def apply_palette(self, palette):
        settings = QtCore.QSettings()
        settings.beginGroup('colors')
        color = palette.color(QtGui.QPalette.Light)
        settings.setValue('light', color)
        color = palette.color(QtGui.QPalette.Highlight)
        settings.setValue('highlight', color)
        color = palette.color(QtGui.QPalette.HighlightedText)
        settings.setValue('highlighted_text', color)
        color = palette.color(QtGui.QPalette.Mid)
        settings.setValue('mid', color)
        color = palette.color(QtGui.QPalette.Midlight)
        settings.setValue('midlight', color)
        color = palette.color(QtGui.QPalette.Dark)
        settings.setValue('dark', color)
        color = palette.color(QtGui.QPalette.Window)
        settings.setValue('window', color)
        color = palette.color(QtGui.QPalette.Button)
        settings.setValue('button', color)
        color = palette.color(QtGui.QPalette.ButtonText)
        settings.setValue('button_text', color)
        color = palette.color(QtGui.QPalette.Text)
        settings.setValue('text', color)
        color = palette.color(QtGui.QPalette.Base)
        settings.setValue('base', color)
        color = palette.color(QtGui.QPalette.WindowText)
        settings.setValue('window_text', color)
        settings.endGroup()

    def update(self):
        for target in self.targets:
            self.apply(target)

    def get_css(self):
        from . import stylesheets
        settings = QtCore.QSettings()
        css_folder = os.path.dirname(stylesheets.__file__)
        css_file = settings.value('css_file', '')
        if not os.path.isfile(css_file):
            css_file = os.path.join(css_folder, 'default.css')
        with open(css_file, 'r') as r:
            css = r.read()
        global_css = os.path.join(css_folder, 'global.css')
        with open(global_css, 'r') as r:
            css = '\n'.join((r.read(), css))
        return css


class StyleDialog(QtWidgets.QDialog):

    def __init__(self, parent):
        super(StyleDialog, self).__init__(parent)
        layout = QtWidgets.QFormLayout()
        self.setLayout(QtWidgets.QVBoxLayout())
        self.layout().addLayout(layout)
        self.choices = QtWidgets.QComboBox(self)
        for key in list(QtWidgets.QStyleFactory.keys()):
            self.choices.addItem(key)
        layout.addRow("Style", self.choices)
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel |
                                             QtWidgets.QDialogButtonBox.Apply)
        buttons.clicked.connect(lambda button: button == buttons.button(QtWidgets.QDialogButtonBox.Apply)
                                               and self.apply())
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.layout().addWidget(buttons)
        self.apply_callback = []

    def add_apply_callback(self, callback):
        self.apply_callback.append(callback)

    def apply(self):
        for callback in self.apply_callback:
            callback()

