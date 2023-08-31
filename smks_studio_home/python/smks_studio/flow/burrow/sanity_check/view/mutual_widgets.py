from qtpy import QtWidgets, QtCore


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

    def __init__(self, orient=0, style=0, parent=None):
        """Generate a simple line.

        :param orient: Set the line orientation style to be used (vertical = 0 or horizontal = 1),
            defaults to 0
        :type orient: int
        :param style: Set the line drawing style to be used (plain = 0 or raised = 1 ),
            default to 0
        :type style: int
        """
        super().__init__(parent=parent)

        self.orient = orient
        self.style = style

        self.line_orient_V = QtWidgets.QFrame.VLine
        self.line_orient_H = QtWidgets.QFrame.HLine
        self.line_style_P = QtWidgets.QFrame.Plain
        self.line_style_R = QtWidgets.QFrame.Raised

        self._build_ui()

    def _build_ui(self):
        self.setFrameStyle(self.line_orient_H if self.orient else self.line_orient_V)
        self.setFrameShadow(self.line_style_R if self.style else self.line_style_P)
