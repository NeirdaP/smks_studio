from qtpy import QtWidgets


"""
Hold common widgets used multiple times in various part of the sanity check's GUI.
"""


class ButtonModel(QtWidgets.QPushButton):

    def __init__(self, title, parent=None):
        super().__init__(parent=parent)

        self.setText(title)
