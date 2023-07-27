from qtpy import QtCore
from kabaret.app.ui.gui.widgets.editors.python_value import PythonValueEditor


class SmksPythonValueEditor(PythonValueEditor):

    def __init__(self, parent, options):
        super(SmksPythonValueEditor, self).__init__(parent, options)
        self.setTextMargins(6, 0, 0, 0)

    def sizeHint(self):
        return QtCore.QSize(250, 25)

    @classmethod
    def can_edit(cls, editor_type_name):
        if editor_type_name is None:
            return True
        return False
