from qtpy import QtWidgets, QtCore

from kabaret.app.ui.gui.widgets.editors.interface import Editor_Interface


class PathEditor(QtWidgets.QWidget, Editor_Interface):
    """
    Text field + file browser
    Editor Type Names:
        path
    """

    @classmethod
    def can_edit(cls, editor_type_name):
        return editor_type_name in ('path',)

    def __init__(self, parent, options):
        QtWidgets.QWidget.__init__(self, parent)
        Editor_Interface.__init__(self, parent)

        self._filter = '*'

        self._path_line_edit = QtWidgets.QLineEdit()
        self.path_browse_btn = QtWidgets.QPushButton('...')

        self.setLayout(QtWidgets.QHBoxLayout())
        self.layout().addWidget(self._path_line_edit, 9)
        self.layout().addWidget(self.path_browse_btn, 1)
        self.layout().setContentsMargins(0, 0, 0, 0)
        self.path_browse_btn.clicked.connect(self._browse_path)
        self._path_line_edit.returnPressed.connect(self.apply)

        self.apply_options(options)

    def _browse_path(self):
        path = QtWidgets.QFileDialog.getOpenFileName(self, "Select Media", self._path_line_edit.text(),
                                                     self._filter)
        if isinstance(path, tuple):
            # pyside vs pyqt :/
            path, ok = path
        if path:
            self._path_line_edit.setText(path)
            self.apply()

    def apply_options(self, options):
        self._filter = options.get('filter', '*')

    def set_editable(self, b):
        '''
        Must be implemented to prevent editing if b is False.
        Visual cue show also be given to the user.
        '''
        self._path_line_edit.setReadOnly(not b)
        self.path_browse_btn.setEnabled(b)

    def update(self):
        super(PathEditor, self).update()
        value = self.fetch_value()
        self._path_line_edit.setText(str(value))
        self._on_updated()

    def get_edited_value(self):
        return self._path_line_edit.text()

    def _show_applied(self):
        '''
        Must be implemented to show that the displayed value
        as been saved.
        In a clean scenario, applying edits will trigger an update()
        and this state should disapear.
        If you are using the Editor without this kind of round trip,
        you can call update here.
        '''
        self.setProperty('applying', True)

    def _show_clean(self):
        '''
        Must be implemented to show that the displayed value is
        up to date.
        '''
        self.setProperty('edited', False)
        self.setProperty('applying', False)
        self.style().polish(self)

    def _show_error(self, error_message):
        '''
        Must be implemented to show that the given error occured.
        '''
        self.setProperty('error', True)
        self.style().polish(self)
        self.setToolTip('!!!\nERROR: %s' % (error_message,))
