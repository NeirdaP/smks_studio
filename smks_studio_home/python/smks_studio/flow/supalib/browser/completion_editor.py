from qtpy import QtWidgets, QtCore

from kabaret.app.ui.gui.widgets.editors import PythonValueEditor


class CompletionEditor(PythonValueEditor):
    '''
    This editor lets you enter password text value.

    Editor Type Names:
        password
    '''

    @classmethod
    def can_edit(cls, editor_type_name):
        '''
        Must be implemented to return True if the given editor_type_name
        matches this editor.
        '''
        return editor_type_name in ('completion',)

    def __init__(self, parent, options):
        super(CompletionEditor, self).__init__(parent, options)

    def needs_choices(self):
        '''
        Must be overriden by editor presenting a choice of possible values.
        '''
        return True

    def update(self):
        super(CompletionEditor, self).update()
        value, choices = self.fetch_value()
        self.setText(str(value))
        self._on_updated()
        completer = QtWidgets.QCompleter(choices)
        completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        self.setCompleter(completer)

