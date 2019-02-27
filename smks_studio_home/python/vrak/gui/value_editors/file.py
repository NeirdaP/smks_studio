from qtpy import QtWidgets

from slop.gui.widgets.value_editors.python_value import PythonValueEditor
from ...entities.value_types import File


class FileDialog(PythonValueEditor):

    def _after_set(self):

        initial = self._value.evaluated()
        dialog = QtWidgets.QFileDialog(self.parentWidget(), "Select File", initial, "*")
        dialog.setFileMode(QtWidgets.QFileDialog.AnyFile)
        if not dialog.exec_():
            return

        files = dialog.selectedFiles()
        if not files:
            return

        self._set_value(File(files[0]))
