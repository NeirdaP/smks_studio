from qtpy import QtWidgets


"""
Hold common widgets used multiple times in various part of the sanity check's GUI.
"""


class ButtonModel(QtWidgets.QPushButton):

    def __init__(self, title, parent=None):
        """Generate basic button model.

        :param title: Define the actual title of the button
        :type title: str
        """
        super().__init__(parent=parent)

        self.setText(title)


class LineModel(QtWidgets.QFrame):

    def __init__(self, style=0, parent=None):
        """Generate line separator.

        :param style: Set the line style to be used (vertical > 0 or horizontal > 1), defaults to 0
        :type style: int
        """
        super().__init__(parent=parent)

        self.style = style

        self.line_style_V = QtWidgets.QFrame.VLine
        self.line_style_H = QtWidgets.QFrame.HLine

        self._init_widgets()
        self._build_ui()

    def _init_widgets(self):
        pass

    def _build_ui(self):
        self.setFrameStyle(self.line_style_H if self.style else self.line_style_V)
